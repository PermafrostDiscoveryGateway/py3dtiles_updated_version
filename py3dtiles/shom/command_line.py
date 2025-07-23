import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from subprocess import check_output

from jinja2 import Environment, FileSystemLoader

clamav_version_pattern = (
    r"^(?P<name>\w+)\s+(?P<version>[\d.]+)/(?P<rev>\d+)/(?P<date>.+)$"
)

display_date_format = "%Y-%m-%d %X"


def transform_clamav_output(text: str) -> str:
    lines = text.strip().splitlines()

    # Remove the first line
    # looks like: "Checking configuration file in ..."
    lines = lines[1:]

    result = []
    skip_next = False
    in_table = False
    for i, line in enumerate(lines):
        if skip_next:
            skip_next = False
            continue
        # Detect title + underline (-----)
        if i + 1 < len(lines) and re.fullmatch(r"-{3,}", lines[i + 1]):
            result.append(f"## {line.strip()}")
            skip_next = True  # Skip the underline
        elif re.fullmatch(r".* not found", line):
            # skip clamav-filter.conf not found and similar lines
            continue
        else:
            # match: name = value
            match = re.fullmatch(r"(?P<name>.+) = (?P<value>.+)", line)
            if match is None:
                # match: name disabled or name enabled
                match = re.fullmatch(r"(?P<name>.+) (?P<value>disabled|enabled)", line)
            if match is None:
                # match: name : value
                match = re.fullmatch(r"(?P<name>.+): (?P<value>.+)", line)
            if match is None:
                in_table = False
                result.append(line)
            else:
                if not in_table:
                    result.append("option | valeur")
                    result.append("--- | ---")
                in_table = True
                result.append(f"{match.group('name')} | {match.group('value')}")

    return "\n".join(result)


def main() -> None:
    env = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"))
    template = env.get_template("certificat_innocuite.md.j2")

    analyse_date = datetime.now(timezone.utc).strftime(display_date_format)
    analyse_id = check_output(["git", "rev-parse", "HEAD"]).decode("UTF-8")

    # get info
    # looks like ClamAV 1.4.3/27703/Fri Jul 18 10:36:27 2025
    version_info = check_output(["clamscan", "--version"]).decode("UTF-8")
    match = re.match(clamav_version_pattern, version_info)
    if match:
        antivirus_name = match.group("name")
        antivirus_version = match.group("version")
        base_version = match.group("rev")
        base_updated_date = match.group("date")
        base_updated_date = datetime.strptime(base_updated_date, "%c").strftime(
            display_date_format
        )
    else:
        print("No match found")
        sys.exit(1)

    antivirus_options = transform_clamav_output(
        check_output(["clamconf", "--non-default"]).decode("UTF-8")
    )
    scan_summary = check_output(
        [
            "clamscan",
            "-r",
            "--infected",
            "--exclude-dir",
            ".venv*",
            "--exclude-dir",
            "docs",
            "--exclude-dir",
            "public",
            ".",
        ]
    ).decode("UTF-8")

    # parse global status
    infected_match = re.search(r"Infected files:\s+(\d+)", scan_summary)
    global_status_ok = infected_match is not None and int(infected_match.group(1)) == 0

    # template
    data = {
        "analyse_date": analyse_date,
        "analyse_id": analyse_id,
        "global_status_ok": global_status_ok,
        "antivirus_name": antivirus_name,
        "antivirus_version": antivirus_version,
        "base_version": base_version,
        "base_updated_date": base_updated_date,
        "antivirus_options": antivirus_options,
        "scan_summary": transform_clamav_output(scan_summary),
    }
    rendered = template.render(data)
    print(rendered)

    # - clamascan --version
    # - clamconf --non-default
    # - clamscan -r --infected .
