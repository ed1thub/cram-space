def is_student(user):
    return user.is_authenticated and set(
        user.groups.values_list("name", flat=True)
    ) == {"Student"}
