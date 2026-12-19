def parse_line(line):
    return [cell.strip() for cell in line.split(",")]


def load(text):
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return []
    header = parse_line(lines[0])
    return [dict(zip(header, parse_line(line))) for line in lines[1:]]
