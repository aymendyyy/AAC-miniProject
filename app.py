import re
from statistics import mean

from flask import Flask, jsonify, render_template, request

from sorting_module import ALGORITHMS, generate_array, trace_sort

app = Flask(__name__)

MAX_SIZE = 10_000
TRACE_LIMIT = 40
WEB_REPEATS = 5
GENERATED_TYPES = ("random", "sorted", "reverse")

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
