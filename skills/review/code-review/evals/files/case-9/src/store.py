def load_items(path):
    with open(path) as handle:
        return eval(handle.read())
