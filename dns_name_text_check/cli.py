import os
import stat
import sys


USAGE = "usage: dns-name-text-check <path>\n"


def parse(data):
    if any(byte not in (9, 10) and not 32 <= byte <= 126 for byte in data):
        return "bad-line", None
    if data.endswith(b"\n"):
        data = data[:-1]
    if b"\n" in data:
        return "bad-line", None

    # Find the comment and classify unescaped syntax in the token.
    i = 0
    end = len(data)
    bad_line = False
    bad_quote = False
    last_dot = False
    while i < len(data):
        c = data[i]
        if c == 59:
            end = i
            break
        last_dot = c == 46
        if c in (9, 32, 40, 41):
            bad_line = True
        if c == 34:
            bad_quote = True
        if c == 92:
            last_dot = False
            i += 1
            if i < len(data):
                if data[i] == 34:
                    bad_quote = True
                if 48 <= data[i] <= 57:
                    count = 0
                    while i < len(data) and 48 <= data[i] <= 57 and count < 3:
                        i += 1
                        count += 1
                    continue
        i += 1
    token = data[:end]
    if not token or bad_line:
        return "bad-line", None
    if token == b"@":
        return "no-origin", None
    if token != b"." and not last_dot:
        return "relative-name", None
    if bad_quote:
        return "bad-quote", None
    if token == b".":
        return None, "."

    labels = []
    label = []
    i = 0
    while i < len(token):
        c = token[i]
        if c == 46:
            labels.append(label)
            label = []
            i += 1
        elif c == 92:
            i += 1
            if i == len(token):
                return "bad-escape", None
            c = token[i]
            if 48 <= c <= 57:
                digits = token[i:i + 3]
                if len(digits) != 3 or any(not 48 <= d <= 57 for d in digits):
                    return "bad-escape", None
                c = int(digits)
                if c > 255:
                    return "bad-escape", None
                i += 3
            else:
                i += 1
            label.append(c)
        else:
            label.append(c)
            i += 1
    if any(not label for label in labels):
        return "empty-label", None
    if any(len(label) > 63 for label in labels):
        return "long-label", None
    if 1 + sum(1 + len(label) for label in labels) > 255:
        return "long-name", None
    def render(label):
        return "".join(chr(c) if 33 <= c <= 126 and c not in (34, 40, 41, 46, 59, 92)
                       else "\\%03d" % c for c in label)
    return None, ".".join(render(label) for label in labels) + "."


def main():
    args = sys.argv[1:]
    if len(args) != 1 or "\n" in args[0] or (args[0].startswith("-") and args[0] not in ("-h", "--help")):
        sys.stderr.write(USAGE)
        return 2
    if args[0] in ("-h", "--help"):
        sys.stdout.write("dns-name-text-check: check one absolute DNS name in master-file text\n" + USAGE)
        return 0
    try:
        mode = os.lstat(args[0]).st_mode
        if stat.S_ISLNK(mode):
            print("error symlink")
            return 1
        if stat.S_ISDIR(mode):
            print("error unreadable")
            return 1
        with open(args[0], "rb") as source:
            data = source.read(4097)
    except OSError:
        print("error unreadable")
        return 1
    if len(data) >= 4097:
        print("error too-large")
        return 1
    error, name = parse(data)
    if error:
        print("error " + error)
        return 1
    print("name " + name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
