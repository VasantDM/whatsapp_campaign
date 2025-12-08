from django import template
from datetime import timedelta

register = template.Library()

@register.filter
def add_days(date_value, days):
    try:
        days = int(days)
        return date_value + timedelta(days=days)
    except:
        return date_value
