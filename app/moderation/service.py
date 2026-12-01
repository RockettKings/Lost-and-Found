class CannotBanAdmin(Exception):
    pass

def ban_account(user):
    """Permanently ban a non-admin account."""

    if user.is_admin:
        raise CannotBanAdmin("Admin accounts cannot be banned.")

    already_banned = user.is_banned
    user.is_banned = True

    return not already_banned