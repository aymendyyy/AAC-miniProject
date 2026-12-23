import re
from decimal import Decimal
from statistics import mean

from flask import Flask, jsonify, render_template, request

import graph_module
import searching_module
from sorting_module import ALGORITHMS, generate_array, trace_sort

app = Flask(__name__)

MAX_SIZE = 10_000
TRACE_LIMIT = 40
WEB_REPEATS = 5
GENERATED_TYPES = ("random", "sorted", "reverse")
SEARCH_LIMIT = 2000
TREE_REPLAY_LIMIT = 60
VERTEX_LIMIT = 100
EDGE_LIMIT = 1000

# Best, average and worst time, then auxiliary space.
COMPLEXITIES = {
    "insertion": {
        "name": "Insertion Sort",
        "best": "O(n)",
        "average": "O(n²)",
        "worst": "O(n²)",
        "space": "O(1)",
        "optimization": "Shift larger elements to make space for the key.",
    },
    "bubble": {
        "name": "Bubble Sort",
        "best": "O(n)",
        "average": "O(n²)",
        "worst": "O(n²)",
        "space": "O(1)",
        "optimization": "Stop after a pass with no swaps and skip the sorted suffix.",
    },
    "merge": {
        "name": "Merge Sort",
        "best": "O(n)",
        "average": "O(n log n)",
        "worst": "O(n log n)",
        "space": "O(n)",
        "optimization": "Reuse one temporary array and skip merges when both halves are already in order.",
    },
    "shell": {
        "name": "Shell Sort",
        "best": "O(n log n)",
        "average": "Gap-dependent",
        "worst": "O(n²)",
        "space": "O(1)",
        "optimization": "Move elements across halving gaps before the final insertion pass.",
    },
}


def validate_array(values, limit):
    if not isinstance(values, list):
        raise ValueError("Enter a list of integers.")
    if limit is not None and len(values) > limit:
        raise ValueError(f"Use at most {limit:,} integers.")
    if any(type(value) is not int for value in values):
        raise ValueError("Every array value must be an integer.")
    return values


def make_dataset(kind, values, size, manual_limit=MAX_SIZE):
    if kind == "manual":
        return validate_array(values, manual_limit)
    if kind not in GENERATED_TYPES:
        raise ValueError("Choose a valid dataset type.")
    if type(size) is not int or not 0 <= size <= MAX_SIZE:
        raise ValueError("Enter a whole-number size from 0 to 10,000.")
    return generate_array(size, kind)


def select_algorithms(algorithm):
    if algorithm == "all":
        return ALGORITHMS
    if not isinstance(algorithm, str) or algorithm not in ALGORITHMS:
        raise ValueError("Choose a valid sorting algorithm.")
    return (algorithm,)


def benchmark(original, algorithms, repeats):
    expected = sorted(original)
    rows = []
    for key in algorithms:
        sort = ALGORITHMS[key]
        durations = []
        for _ in range(repeats):
            values = original.copy()
            metrics = sort(values)
            if values != expected:
                raise RuntimeError(f"{COMPLEXITIES[key]['name']} produced an incorrect result.")
            durations.append(metrics.time_ns)

        average_ns = mean(durations)
        rows.append({
            "algorithm": key,
            **COMPLEXITIES[key],
            "sorted_array": values,
            "comparisons": metrics.comparisons,
            "movements": metrics.movements,
            "swaps": metrics.swaps,
            "time_ns": average_ns,
            "time_ms": round(average_ns / 1_000_000, 6),
        })
    return rows


def parse_manual(text):
    if not text.strip():
        return []
    values = []
    for group in text.split(","):
        for token in group.split() or [""]:
            if not re.fullmatch(r"[+-]?[0-9]+", token):
                raise ValueError("Enter whole numbers separated by commas or spaces.")
            try:
                number = int(token)
            except ValueError:
                raise ValueError("Each input must fit within ±9,007,199,254,740,991.") from None
            if abs(number) > 2**53 - 1:
                raise ValueError("Each input must fit within ±9,007,199,254,740,991.")
            values.append(number)
    return values


@app.route("/", methods=["GET", "POST"])
def home():
    form = {
        "type": request.form.get("type", "manual"),
        "array": request.form.get("array", "9, 3, 7, 1, 5, 2"),
        "size": request.form.get("size", "100"),
        "algorithm": request.form.get("algorithm", "all"),
    }
    error = None
    original = None
    results = []
    if request.method == "POST":
        try:
            algorithms = select_algorithms(form["algorithm"])
            values = parse_manual(form["array"]) if form["type"] == "manual" else None
            size = form["size"].strip()
            size = int(size) if re.fullmatch(r"[0-9]{1,5}", size) else None
            original = make_dataset(form["type"], values, size)
            results = benchmark(original, algorithms, WEB_REPEATS)
        except (ValueError, RuntimeError) as exc:
            error = str(exc)

    return render_template(
        "index.html", form=form, algorithms=COMPLEXITIES, original=original,
        results=results, error=error, repeats=WEB_REPEATS, trace_limit=TRACE_LIMIT,
        max_size=MAX_SIZE,
    )


def form_integer(raw, name, minimum, maximum):
    try:
        value = int(raw)
    except ValueError:
        value = None
    if value is None or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be a whole number from {minimum} to {maximum}.")
    return value


def search_entries(text):
    if "=" not in text:
        return [(key, str(key)) for key in parse_manual(text)]

    entries = []
    for line in text.splitlines():
        if not line.strip():
            continue
        key, separator, value = line.partition("=")
        keys = parse_manual(key)
        if len(keys) != 1:
            raise ValueError("Enter one integer key per line when using key=value.")
        value = value.strip() if separator else str(keys[0])
        if len(value) > 80:
            raise ValueError("A symbol table value can contain up to 80 characters.")
        entries.append((keys[0], value))
    return entries


@app.route("/searching", methods=["GET", "POST"])
def searching():
    defaults = {
        "structure": "linear", "dataset": "9, 3, 7, 1, 5, 2", "size": "20",
        "operation": "search", "key": "7", "value": "",
    }
    form = {name: request.form.get(name, default) for name, default in defaults.items()}
    error = None
    result = None
    replay = None
    if request.method == "POST":
        try:
            structure = form["structure"]
            if structure not in searching_module.STRUCTURES:
                raise ValueError("Choose a valid search structure.")
            if request.form.get("action") == "generate":
                size = form_integer(form["size"], "Dataset size", 0, SEARCH_LIMIT)
                form["dataset"] = ", ".join(map(str, generate_array(size, "random")))
            else:
                operation = form["operation"]
                if operation not in ("search", "insert", "delete"):
                    raise ValueError("Choose a valid operation.")
                keys = parse_manual(form["key"])
                if len(keys) != 1:
                    raise ValueError("Enter one integer key.")
                key = keys[0]
                pairs = search_entries(form["dataset"])
                adds_entry = operation == "insert" and (
                    structure == "linear" or all(existing != key for existing, _ in pairs)
                )
                if len(pairs) + adds_entry > SEARCH_LIMIT:
                    raise ValueError(f"Use at most {SEARCH_LIMIT:,} dataset entries.")

                is_hash = structure == "hash"
                value = form["value"].strip() or str(key)
                if is_hash and operation == "insert" and (
                    len(value) > 80 or value.splitlines() != [value]
                ):
                    raise ValueError("Enter a symbol table value of up to 80 characters on one line.")
                entries = pairs if is_hash else [existing for existing, _ in pairs]
                updated, result = searching_module.run_operation(
                    structure, entries, operation, key, value,
                )
                if structure == "bst" and max(len(set(entries)), len(updated)) <= TREE_REPLAY_LIMIT:
                    replay = searching_module.tree_replay(entries, operation, key)
                if is_hash:
                    form["dataset"] = "\n".join(f"{key}={value}" for key, value in updated)
                else:
                    form["dataset"] = ", ".join(map(str, updated))
        except ValueError as exc:
            error = str(exc)

    return render_template(
        "searching.html", form=form, structures=searching_module.STRUCTURES,
        result=result, error=error, limit=SEARCH_LIMIT, replay=replay,
        tree_replay_limit=TREE_REPLAY_LIMIT,
    )


def graph_input(vertices_text, edges_text):
    vertices = vertices_text.replace(",", " ").split()
    if not 1 <= len(vertices) <= VERTEX_LIMIT:
        raise ValueError(f"Enter 1 to {VERTEX_LIMIT} vertices.")
    if any(not re.fullmatch(r"[\w-]{1,24}", vertex) for vertex in vertices):
        raise ValueError("Vertex labels must use 1 to 24 letters, digits, underscores, or hyphens.")
    if len(set(vertices)) != len(vertices):
        raise ValueError("Vertex labels must be unique.")

    edges = []
    for number, line in enumerate(edges_text.splitlines(), start=1):
        parts = line.replace(",", " ").split()
        if not parts:
            continue
        if len(parts) not in (2, 3):
            raise ValueError(f"Edge line {number} needs two vertices and an optional weight.")
        weight = parts[2] if len(parts) == 3 else "1"
        if not re.fullmatch(r"(?:[0-9]{1,9}(?:\.[0-9]{1,6})?|\.[0-9]{1,6})", weight):
            raise ValueError(
                f"Edge line {number} needs a nonnegative weight with up to "
                "9 whole digits and 6 decimal places."
            )
        edges.append((parts[0], parts[1], Decimal(weight)))
        if len(edges) > EDGE_LIMIT:
            raise ValueError(f"Use at most {EDGE_LIMIT:,} edges.")
    return vertices, edges


@app.route("/graphs", methods=["GET", "POST"])
def graphs():
    defaults = {
        "vertices": "A, B, C, D, E", "edges": "A B 4\nA C 1\nC B 2\nB D 1\nC D 5\nD E 3",
        "algorithm": "bfs", "source": "A", "destination": "E",
        "vertex_count": "6", "edge_count": "8",
    }
    form = {name: request.form.get(name, default) for name, default in defaults.items()}
    directed = request.form.get("directed") == "yes"
    result = None
    replay = None
    error = None
    if request.method == "POST":
        try:
            if request.form.get("action") == "generate":
                count = form_integer(form["vertex_count"], "Vertex count", 1, VERTEX_LIMIT)
                edge_count = form_integer(form["edge_count"], "Edge count", 0, EDGE_LIMIT)
                vertices, edges = graph_module.generate_graph(count, edge_count, directed)
                form["vertices"] = ", ".join(vertices)
                form["edges"] = "\n".join(f"{a} {b} {weight}" for a, b, weight in edges)
                form["source"], form["destination"] = vertices[0], vertices[-1]
            else:
                vertices, edges = graph_input(form["vertices"], form["edges"])
                graph = graph_module.make_graph(vertices, edges, directed)
                algorithm = form["algorithm"]
                if algorithm not in graph_module.ALGORITHMS:
                    raise ValueError("Choose a valid graph algorithm.")
                source, destination = form["source"].strip(), form["destination"].strip()
                if source not in graph or destination not in graph:
                    raise ValueError("Choose source and destination vertices that exist in the graph.")
                result = graph_module.run_algorithm(graph, algorithm, source, destination)
                replay = graph_module.graph_replay(
                    graph, edges, directed, algorithm, source, destination,
                )
        except ValueError as exc:
            error = str(exc)

    return render_template(
        "graphs.html", form=form, directed=directed,
        vertices=form["vertices"].replace(",", " ").split()[:VERTEX_LIMIT],
        algorithms=graph_module.ALGORITHMS, result=result, error=error, replay=replay,
        vertex_limit=VERTEX_LIMIT, edge_limit=EDGE_LIMIT,
    )


def json_object():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Send a JSON object.")
    return data


@app.errorhandler(ValueError)
def invalid_api_input(error):
    return jsonify(error=str(error)), 400


@app.errorhandler(RuntimeError)
def invalid_sort_result(error):
    app.logger.error("%s", error)
    return jsonify(error="The sorting result could not be verified."), 500


@app.post("/api/sort")
def sort_array():
    data = json_object()
    algorithms = select_algorithms(data.get("algorithm", "all"))
    original = make_dataset(
        data.get("type", "manual"), data.get("array"), data.get("size"),
        manual_limit=None,
    )
    return jsonify(original_array=original, results=benchmark(original, algorithms, 1))


@app.post("/api/compare")
def compare_algorithms():
    original = validate_array(json_object().get("array"), MAX_SIZE)
    results = benchmark(original, ALGORITHMS, WEB_REPEATS)
    for row in results:
        row["algorithm"] = row.pop("name")
        del row["sorted_array"]
    return jsonify(original_array=original, results=results)


@app.post("/api/trace")
def visualize_algorithm():
    data = json_object()
    original = validate_array(data.get("array"), TRACE_LIMIT)
    algorithm = data.get("algorithm")
    if not isinstance(algorithm, str) or algorithm not in ALGORITHMS:
        raise ValueError("Choose a sorting algorithm to visualize.")
    return jsonify(algorithm=COMPLEXITIES[algorithm]["name"], steps=trace_sort(original, algorithm))


if __name__ == "__main__":
    app.run()
