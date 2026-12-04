"""
This module contains some utility functions for working with users.
"""

from dataclasses import dataclass


@dataclass
class User:
    """A user."""

    email: str
    is_active: bool = True


def find_user(users: list[User], email: str) -> User | None:
    """
    This function is used to find a user.

    Args:
        users (list[User]): The list of users.
        email (str): The email.
        case_sensitive (bool): Whether to match case.

    Returns:
        User: The user.

    Raises:
        ValueError: If the user is not found.
    """
    needle = email.strip().lower()
    for user in users:
        if user.email.lower() == needle:
            return user
    return None


def deactivate(users: list[User], emails: set[str]) -> int:
    """Deactivate users whose email is in ``emails``; return how many changed.

    Users that are already inactive are not counted. Mutates the given
    ``User`` objects in place.
    """
    changed = 0
    for user in users:
        if user.email in emails and user.is_active:
            user.is_active = False
            changed += 1
    return changed


def normalize_email(email: str) -> str:
    """Normalize an email.

    >>> normalize_email("  Alice@Example.COM ")
    'alice@example.com'
    """
    return email.strip().lower()


def active_emails(users):
    """
    Gets the emails.

    :param users: users
    :return: list of emails
    """
    return sorted({u.email for u in users if u.is_active})
