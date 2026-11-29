from rest_framework.request import Request
from rest_framework.test import APIRequestFactory

from apps.core.api.pagination import StandardPagination


def test_paginated_response_is_wrapped_in_the_convention():
    paginator = StandardPagination()
    request = Request(APIRequestFactory().get("/items/?page=2&page_size=2"))
    page = paginator.paginate_queryset(list(range(5)), request)
    response = paginator.get_paginated_response(page, message="Items.")
    assert response.data["message"] == "Items."
    data = response.data["data"]
    assert data["count"] == 5
    assert data["results"] == [2, 3]
    assert "page=3" in data["next"]
    assert data["previous"] is not None


def test_page_size_is_capped():
    paginator = StandardPagination()
    request = Request(APIRequestFactory().get("/items/?page_size=1000"))
    assert paginator.get_page_size(request) == 100
