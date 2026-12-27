import secrets


def issue_code(width):
    return ''.join(secrets.choice('0123456789') for _ in range(width))
