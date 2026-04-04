from state.news_state import CURRENT_PAGE

def select_article_from_command(command: str):
    articles = CURRENT_PAGE["articles"]

    # Word-based selection (spoken numbers)
    word_numbers = {
        "one": 0, "first": 0,
        "two": 1, "second": 1,
        "three": 2, "third": 2,
        "four": 3, "fourth": 3,
        "five": 4, "fifth": 4,
        "six": 5, "sixth": 5,
        "seven": 6, "seventh": 6,
        "eight": 7, "eighth": 7,
        "nine": 8, "ninth": 8,
        "ten": 9, "tenth": 9
    }

    for word, index in word_numbers.items():
        if word in command:
            if index < len(articles):
                return index

    # Number-based selection ("1", "2", etc.)
    for i, article in enumerate(articles):
        if str(i + 1) in command:
            return i

    # Topic-based selection (category)
    for i, article in enumerate(articles):
        if article["category"] in command:
            return i

    # Sequential read ("next")
    last = CURRENT_PAGE["last_read_index"]
    if "next" in command and last is not None:
        if last + 1 < len(articles):
            return last + 1

    return None