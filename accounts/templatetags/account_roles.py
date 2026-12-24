from django import template

from accounts.identity import person_label
from accounts.roles import application_role

register = template.Library()
register.simple_tag(application_role)
register.filter(person_label)
