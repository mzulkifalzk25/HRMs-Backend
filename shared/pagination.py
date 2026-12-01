from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class StandardPagination(PageNumberPagination):
    """DRF page-number pagination wrapped in the response convention (B.5)."""

    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response(self, data, message: str = "OK") -> Response:
        return Response(
            {
                "message": message,
                "data": {
                    "count": self.page.paginator.count,
                    "next": self.get_next_link(),
                    "previous": self.get_previous_link(),
                    "results": data,
                },
            }
        )

    def get_paginated_response_schema(self, schema):
        return {
            "type": "object",
            "properties": {
                "message": {"type": "string"},
                "data": super().get_paginated_response_schema(schema),
            },
        }


class ExportPagination(StandardPagination):
    """Lists the frontend exports to CSV with `page_size=5000` (contract B.5, S.5)."""

    max_page_size = 5000
