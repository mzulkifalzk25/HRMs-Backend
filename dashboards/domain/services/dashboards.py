"""Role dashboards (J.5): one aggregate per role, already scoped. Fields that the frontend now
loads from live services are still returned because its schemas require them (S.4)."""

from datetime import timedelta

from rest_framework.fields import DateTimeField

from attendance.domain.services.summary import today_summary
from attendance.models import AttendanceRecord, CheckInStatus
from attendance.queries import active_people, on_leave_employee_ids
from audit.models import AuditEntry
from company_settings.queries import holiday_dates
from departments.models import Department
from employees.domain.services.scope import visible_employee_ids
from employees.models import Employee
from leave.domain.duration import leave_dates
from leave.domain.services.ledger import ensure_allocated
from leave.domain.workflow import OPEN_STATUSES
from leave.models import LeaveRequest, LeaveStatus
from leave.queries import compute_balances, visible_requests
from leave.use_cases.leave import InboxUseCase, SummaryUseCase
from notifications.models import Notification
from projects.models import Project
from shared import clock

TREND_DAYS = 14
RECENT = 10
_instant = DateTimeField().to_representation


def _team_attendance(viewer) -> dict:
    summary = today_summary(viewer)
    return {
        k: summary[k] for k in ("total", "present", "late", "on_leave", "not_checked_in", "absent")
    }


def _today_status(checked_in: bool, check_in_status: str | None, on_leave: bool) -> str:
    """`present`, `late`, `on_leave` or `not_checked_in` (`absent` is not derived, Q-ATT-02)."""
    if checked_in:
        return "late" if check_in_status == CheckInStatus.LATE else "present"
    return "on_leave" if on_leave else "not_checked_in"


def _team(viewer) -> list[dict]:
    organization = viewer.organization
    today = clock.local_today(organization)
    ids = visible_employee_ids(viewer) or set()
    people = (
        active_people(organization)
        .filter(pk__in=ids)
        .select_related("user", "designation")
        .order_by("user__last_name", "user__first_name")
    )
    records = dict(
        AttendanceRecord.objects.for_org(organization)
        .filter(date=today, employee_id__in=ids, check_in_at__isnull=False)
        .values_list("employee_id", "check_in_status")
    )
    on_leave = on_leave_employee_ids(organization, today)
    return [
        {
            "id": str(p.pk),
            "name": p.user.full_name,
            "designation": p.designation.title if p.designation else "—",
            "today_status": _today_status(
                p.pk in records, records.get(p.pk), str(p.pk) in on_leave
            ),
        }
        for p in people
    ]


def _leave_item(request: LeaveRequest) -> dict:
    return {
        "id": str(request.pk),
        "employee_name": request.employee.user.full_name,
        "leave_type": request.leave_type,
        "start_date": request.start_date,
        "end_date": request.end_date,
        "requested_days": request.requested_days,
        "status": request.status,
        "submitted_at": _instant(request.submitted_at),
    }


def _tasks(viewer, stages: tuple[str, ...] | None = None) -> list[dict]:
    items = InboxUseCase().execute(viewer, "pending")
    return [
        {
            "id": str(r.pk),
            "employee_name": r.employee.user.full_name,
            "leave_type": r.leave_type,
            "start_date": r.start_date,
            "end_date": r.end_date,
            "requested_days": r.requested_days,
            "stage": stage,
            "submitted_at": _instant(r.submitted_at),
        }
        for r, stage in items
        if stages is None or stage in stages
    ]


def _activity(entries) -> list[dict]:
    return [
        {
            "id": str(e.pk),
            "actor": e.actor_name,
            "action": e.action,
            "target": e.entity_label,
            "at": _instant(e.at),
        }
        for e in entries[:RECENT]
    ]


# --- per role -----------------------------------------------------------------------------


def hr_dashboard(viewer) -> dict:
    organization = viewer.organization
    today = clock.local_today(organization)
    people = active_people(organization)
    records = AttendanceRecord.objects.for_org(organization)
    todays = dict(
        records.filter(date=today, check_in_at__isnull=False).values_list(
            "employee_id", "check_in_status"
        )
    )
    department_rows = []
    for d in Department.objects.for_org(organization).order_by("name"):
        members = set(people.filter(user__department=d).values_list("pk", flat=True))
        department_rows.append(
            {
                "id": str(d.pk),
                "name": d.name,
                "headcount": len(members),
                "present_today": sum(1 for m in members if m in todays),
            }
        )
    start = today - timedelta(days=TREND_DAYS - 1)
    trend_rows = records.filter(date__gte=start, date__lte=today, check_in_at__isnull=False)
    trend = {start + timedelta(days=i): {"present": 0, "late": 0} for i in range(TREND_DAYS)}
    for day, status in trend_rows.values_list("date", "check_in_status"):
        trend[day]["present"] += 1
        trend[day]["late"] += status == CheckInStatus.LATE
    return {
        "metrics": {
            "total_employees": people.count(),
            "present_today": len(todays),
            "absent_today": 0,  # Q-ATT-02
            "late_arrivals": sum(1 for s in todays.values() if s == CheckInStatus.LATE),
            "pending_leave_requests": LeaveRequest.objects.for_org(organization)
            .filter(status__in=OPEN_STATUSES)
            .count(),
        },
        "departments": department_rows,
        "attendance_trend": [
            {"date": day, "present": v["present"], "late": v["late"], "absent": 0}
            for day, v in sorted(trend.items())
        ],
        "recent_activity": _activity(AuditEntry.objects.for_org(organization).order_by("-at")),
    }


def _team_leave_requests(viewer) -> list[dict]:
    requests = visible_requests(viewer).exclude(employee_id=viewer.pk).order_by("-submitted_at")
    return [_leave_item(r) for r in requests[:RECENT]]


def manager_dashboard(viewer) -> dict:
    return {
        "team_attendance": _team_attendance(viewer),
        "team_leave_requests": _team_leave_requests(viewer),
        "approval_inbox": _tasks(viewer),
        "team": _team(viewer),
    }


def senior_pm_dashboard(viewer) -> dict:
    organization = viewer.organization
    today = clock.local_today(organization)
    present = set(
        AttendanceRecord.objects.for_org(organization)
        .filter(date=today)
        .values_list("employee_id", flat=True)
    )
    rows = []
    projects = (
        Project.objects.for_org(organization)
        .filter(senior_pm=viewer.pk)
        .select_related("associate_pm__user")
        .prefetch_related("teams__members", "members")
    )
    for project in projects:
        members = {m.pk for t in project.teams.all() for m in t.members.all()}
        members |= {m.pk for m in project.members.all()}
        members &= set(active_people(organization).values_list("pk", flat=True))
        rows.append(
            {
                "id": str(project.pk),
                "project_name": project.name,
                "associate_pm_name": project.associate_pm.user.full_name
                if project.associate_pm
                else None,
                "team_size": len(members),
                "present_today": len(members & present),
                "pending_approvals": LeaveRequest.objects.filter(
                    employee_id__in=members, status__in=OPEN_STATUSES
                ).count(),
            }
        )
    return {
        "project_teams": rows,
        "pending_approvals": _tasks(viewer),
        "team_attendance": _team_attendance(viewer),
        "leave_summary": SummaryUseCase().execute(viewer),
    }


def review_dashboard(viewer) -> dict:
    """Associate PM and Team Lead: their team and the requests waiting for their review."""
    return {
        "team": _team(viewer),
        "team_attendance": _team_attendance(viewer),
        "review_tasks": _tasks(viewer),
    }


def employee_dashboard(viewer) -> dict:
    organization = viewer.organization
    today = clock.local_today(organization)
    employee = Employee.objects.select_related("user").get(pk=viewer.pk)
    record = AttendanceRecord.objects.filter(employee=employee, date=today).first()
    on_leave = str(employee.pk) in on_leave_employee_ids(organization, today)
    month_start = today.replace(day=1)
    month = AttendanceRecord.objects.filter(
        employee=employee, date__gte=month_start, date__lte=today, check_in_at__isnull=False
    )
    holidays = holiday_dates(organization, month_start, today)
    leave_days = sum(
        sum(1 for d in leave_dates(r.start_date, r.end_date, holidays) if month_start <= d <= today)
        for r in LeaveRequest.objects.filter(
            employee=employee,
            status=LeaveStatus.APPROVED,
            end_date__gte=month_start,
            start_date__lte=today,
        )
    )
    ensure_allocated(employee, today.year)
    own_ids = [employee.pk]
    own_ids += list(employee.attendance_records.values_list("pk", flat=True)[:200])
    own_ids += list(employee.leave_requests.values_list("pk", flat=True)[:200])
    notifications = Notification.objects.filter(recipient=viewer).order_by("-created_at")[:5]
    return {
        "today": {
            "date": today,
            "status": _today_status(
                bool(record and record.check_in_at),
                record.check_in_status if record else None,
                on_leave,
            ),
            "check_in_at": _instant(record.check_in_at) if record and record.check_in_at else None,
            "check_out_at": _instant(record.check_out_at)
            if record and record.check_out_at
            else None,
        },
        "month_summary": {
            "present_days": month.count(),
            "late_days": month.filter(check_in_status=CheckInStatus.LATE).count(),
            "leave_days": leave_days,
        },
        "leave_balances": compute_balances(employee, today.year),
        "recent_leave_requests": [
            _leave_item(r)
            for r in LeaveRequest.objects.filter(employee=employee)
            .select_related("employee__user")
            .order_by("-submitted_at")[:5]
        ],
        "notifications": [
            {"id": str(n.pk), "title": n.title, "at": _instant(n.created_at), "read": n.read}
            for n in notifications
        ],
        "recent_activity": _activity(
            AuditEntry.objects.for_org(organization).filter(entity_id__in=own_ids).order_by("-at")
        ),
    }
