from django.core.paginator import Paginator

from .constants import FIRST_PAGE, PAGE_SIZE


def paginate(queryset, page_number=FIRST_PAGE):
    return Paginator(queryset, PAGE_SIZE).get_page(page_number)
