"""Create and manage the people who can sign in to the dashboard.

Run from the repo root:
  docker compose exec backend python manage_users.py add asha --name "Asha Rao" --role supervisor
  docker compose exec backend python manage_users.py password asha
  docker compose exec backend python manage_users.py disable asha     (enable asha undoes it)
  docker compose exec backend python manage_users.py list

Roles: admin (everything), supervisor (visits, cash and debits), tele_caller (calls, mandates and debits),
viewer (look only). The password is asked for, never passed on the command line.
"""
import argparse
import asyncio
import getpass
import os
import re
import sys

import asyncpg

from auth import ROLES, hash_password


def ask_password() -> str:
    # Piped input is accepted so that a script can create an account.
    password = getpass.getpass("Password (12 characters or more): ") if sys.stdin.isatty() else sys.stdin.readline().rstrip("\n")
    if len(password) < 12:
        sys.exit("The password needs at least 12 characters. Nothing was changed.")
    if sys.stdin.isatty() and getpass.getpass("Again: ") != password:
        sys.exit("The passwords are different. Nothing was changed.")
    return password


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add")
    add.add_argument("username")
    add.add_argument("--name", required=True, help="shown in the case history")
    add.add_argument("--role", required=True, choices=ROLES)
    for command in ("password", "disable", "enable"):
        commands.add_parser(command).add_argument("username")
    commands.add_parser("list")
    args = parser.parse_args()

    username = getattr(args, "username", "").lower()
    if args.command != "list" and not re.fullmatch(r"[a-z0-9._-]{2,40}", username):
        sys.exit("A username is 2 to 40 letters, numbers, dots, hyphens or underscores.")
    if args.command == "add" and not re.fullmatch(r"\w[\w .'’\-]{0,59}", args.name):
        sys.exit("Use only letters, numbers, spaces, dots, apostrophes and hyphens in the name (60 at most).")

    db = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:
        if args.command == "list":
            for row in await db.fetch("SELECT username, name, role, active FROM staff_users ORDER BY username"):
                print(f"{row['username']:<20} {row['role']:<12} {row['name']}{'' if row['active'] else '  (disabled)'}")
            return
        if args.command == "add":
            result = await db.execute(
                "INSERT INTO staff_users (username, name, role, password_hash) VALUES ($1, $2, $3, $4) "
                "ON CONFLICT (username) DO NOTHING",
                username, args.name, args.role, hash_password(ask_password()),
            )
            if result.endswith(" 0"):
                sys.exit(f"{username} already exists. Nothing was changed.")
        elif args.command == "password":
            result = await db.execute(
                "UPDATE staff_users SET password_hash = $2 WHERE username = $1", username, hash_password(ask_password())
            )
        else:
            result = await db.execute(
                "UPDATE staff_users SET active = $2 WHERE username = $1", username, args.command == "enable"
            )
        if result.endswith(" 0"):
            sys.exit(f"There is no user called {username}.")
        if args.command in ("password", "disable"):
            # Anyone still signed in with the old password is signed out.
            await db.execute(
                "DELETE FROM staff_sessions WHERE user_id = (SELECT id FROM staff_users WHERE username = $1)", username
            )
        print(f"Done: {args.command} {username}")
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
