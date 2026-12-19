from django import template

from accounts.roles import application_role

register = template.Library()
register.simple_tag(application_role)
