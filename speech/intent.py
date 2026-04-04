def detect_intent(command):
    numbers = {
        "one": 0, "1": 0, "first": 0,
        "two": 1, "2": 1, "second": 1,
        "three": 2, "3": 2, "third": 2,
        "four": 3, "4": 3
    }

    for k, v in numbers.items():
        if k in command:
            return ("CHOICE", v)

    if "read" in command or "news" in command:
        return "READ"

    if "next" in command:
        return "NEXT"

    if "stop" in command:
        return "STOP"

    return "UNKNOWN"
