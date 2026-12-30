#!/usr/bin/env python3
"""Upload a signed Wear OS Watch Face Format AAB to Google Play Developer API.

Targets Wear OS form-factor tracks (`wear:internal`, `wear:beta`, `wear:production`,
or `wear:<custom-closed-track-name>`).

Authentication reads a Google Play service account JSON key from either
`--service-account-file` or the `PLAY_SERVICE_ACCOUNT_JSON` environment variable.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

SCOPES = ["https://www.googleapis.com/auth/androidpublisher"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Upload a signed Wear OS AAB to Google Play Console."
    )
    parser.add_argument("--package", required=True, help="Android package name (e.g. com.aviator1)")
    parser.add_argument("--aab", required=True, type=Path, help="Path to signed release .aab file")
    parser.add_argument(
        "--track",
        default="wear:internal",
        help="Target Play track (default: wear:internal for Wear OS Internal testing). "
        "Examples: wear:internal, wear:beta, wear:production, wear:<closed-track-name>",
    )
    parser.add_argument(
        "--status",
        choices=["completed", "draft", "inProgress", "halted"],
        default="completed",
        help="Release status (default: completed)",
    )
    parser.add_argument(
        "--user-fraction",
        type=float,
        default=None,
        help="Staged rollout fraction (0 < f < 1); required when --status inProgress",
    )
    parser.add_argument("--release-name", default=None, help="Optional release name shown in Play Console")
    parser.add_argument("--release-notes", default="", help="Optional en-US release notes")
    parser.add_argument(
        "--release-notes-lang",
        default="en-US",
        help="BCP-47 language tag for --release-notes (default: en-US)",
    )
    parser.add_argument(
        "--service-account-file",
        type=Path,
        default=None,
        help="Path to Play Console service account JSON key (else uses PLAY_SERVICE_ACCOUNT_JSON env var)",
    )
    parser.add_argument(
        "--changes-not-sent-for-review",
        action="store_true",
        help="Commit edit without sending changes for review immediately",
    )
    parser.add_argument(
        "--allow-non-wear",
        action="store_true",
        help="Allow track names without the 'wear:' prefix",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate inputs and print the release payload without calling Google Play",
    )
    return parser.parse_args()


def load_credentials(sa_file: Path | None):
    from google.oauth2 import service_account

    if sa_file is not None:
        if not sa_file.is_file():
            sys.exit(f"[err] Service account file not found: {sa_file}")
        return service_account.Credentials.from_service_account_file(str(sa_file), scopes=SCOPES)

    raw = os.environ.get("PLAY_SERVICE_ACCOUNT_JSON", "").strip()
    if not raw:
        sys.exit(
            "[err] Missing credentials: set PLAY_SERVICE_ACCOUNT_JSON or pass --service-account-file"
        )
    try:
        info = json.loads(raw)
    except json.JSONDecodeError as exc:
        sys.exit(f"[err] PLAY_SERVICE_ACCOUNT_JSON is not valid JSON: {exc}")
    return service_account.Credentials.from_service_account_info(info, scopes=SCOPES)


def main() -> None:
    args = parse_args()

    if not args.aab.is_file():
        sys.exit(f"[err] AAB file not found: {args.aab}")
    if args.aab.suffix.lower() != ".aab":
        sys.exit(f"[err] Expected an .aab file, got: {args.aab}")
    if not args.allow_non_wear and not args.track.startswith("wear:"):
        sys.exit(
            f"[err] Track '{args.track}' is missing the 'wear:' prefix required for Wear OS tracks "
            "(use wear:internal, wear:beta, wear:production, or wear:<closed-track-name>; "
            "pass --allow-non-wear to override)."
        )
    if args.status == "inProgress":
        if args.user_fraction is None or not (0.0 < args.user_fraction < 1.0):
            sys.exit("[err] --user-fraction (between 0 and 1) is required when --status inProgress")

    release: dict = {
        "status": args.status,
    }
    if args.release_name:
        release["name"] = args.release_name
    if args.user_fraction is not None and args.status == "inProgress":
        release["userFraction"] = args.user_fraction
    if args.release_notes.strip():
        release["releaseNotes"] = [
            {"language": args.release_notes_lang, "text": args.release_notes.strip()}
        ]

    if args.dry_run:
        plan = {
            "package": args.package,
            "aab": str(args.aab),
            "aabSizeBytes": args.aab.stat().st_size,
            "track": args.track,
            "release": release,
            "changesNotSentForReview": args.changes_not_sent_for_review,
        }
        print("[dry-run] Validated upload plan:")
        print(json.dumps(plan, indent=2))
        return

    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = load_credentials(args.service_account_file)
    service = build("androidpublisher", "v3", credentials=creds, cache_discovery=False)
    edits = service.edits()

    print(f"[1/4] Opening edit for {args.package}...")
    edit = edits.insert(packageName=args.package, body={}).execute()
    edit_id = edit["id"]

    try:
        print(f"[2/4] Uploading AAB ({args.aab.name}, {args.aab.stat().st_size:,} bytes)...")
        media = MediaFileUpload(str(args.aab), mimetype="application/octet-stream", resumable=True)
        bundle = edits.bundles().upload(
            packageName=args.package,
            editId=edit_id,
            media_body=media,
        ).execute()
        version_code = str(bundle["versionCode"])
        print(f"      Uploaded versionCode={version_code} (sha256={bundle.get('sha256', 'n/a')})")

        release["versionCodes"] = [version_code]
        if "name" not in release:
            release["name"] = f"v{version_code}"

        print(f"[3/4] Updating track '{args.track}' (status={args.status})...")
        try:
            edits.tracks().update(
                packageName=args.package,
                editId=edit_id,
                track=args.track,
                body={"track": args.track, "releases": [release]},
            ).execute()
        except Exception:
            try:
                avail = edits.tracks().list(packageName=args.package, editId=edit_id).execute()
                names = [t.get("track") for t in avail.get("tracks", [])]
                print(f"[info] Available tracks for {args.package}: {names}", file=sys.stderr)
            except Exception:
                pass
            raise

        print("[4/4] Committing edit...")
        commit_resp = edits.commit(
            packageName=args.package,
            editId=edit_id,
            changesNotSentForReview=args.changes_not_sent_for_review,
        ).execute()
        print(f"[done] Committed edit {commit_resp.get('id', edit_id)} to '{args.track}' for {args.package} (versionCode={version_code}).")
    except Exception:
        # Attempt to clean up the uncommitted edit on failure
        try:
            edits.delete(packageName=args.package, editId=edit_id).execute()
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
