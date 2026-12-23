
import random
import time


class Metrics:
    def __init__(self):
        self.comparisons = 0
        self.movements = 0
        self.swaps = 0
        self.time_ns = 0


# 1. INSERTION SORT
def insertion_sort(a, record=None):
    m = Metrics()
    start = time.perf_counter_ns()

    for i in range(1, len(a)):
        key = a[i]
        j = i - 1

        while j >= 0:
            m.comparisons += 1

            if a[j] > key:
                a[j + 1] = a[j]
                m.movements += 1
                if record:
                    record(f"Shift {a[j]} right to make room for {key}.", [j, j + 1])
                j -= 1
            else:
                break

        a[j + 1] = key
        m.movements += 1
        if record:
            record(f"Place {key} at index {j + 1}.", [j + 1])

    m.time_ns = time.perf_counter_ns() - start
    return m


# 2. OPTIMIZED BUBBLE SORT
def bubble_sort(a, record=None):
    m = Metrics()
    start = time.perf_counter_ns()

    for i in range(len(a) - 1):
        swapped = False

        for j in range(len(a) - 1 - i):
            m.comparisons += 1

            if a[j] > a[j + 1]:
                a[j], a[j + 1] = a[j + 1], a[j]

                m.swaps += 1
                m.movements += 2
                swapped = True
                if record:
                    record(f"Swap {a[j + 1]} and {a[j]}.", [j, j + 1])

        # Optimization: stop if no swaps occurred
        if not swapped:
            if record:
                record("No swaps in this pass. The array is sorted.", [])
            break

    m.time_ns = time.perf_counter_ns() - start
    return m


# 3. MERGE SORT
def merge_sort(a, record=None):
    m = Metrics()
    start = time.perf_counter_ns()

    temp = [0] * len(a)

    def merge_sort_recursive(left, right):
        if left >= right:
            return

        mid = left + (right - left) // 2

        merge_sort_recursive(left, mid)
        merge_sort_recursive(mid + 1, right)

        # Avoid unnecessary merging
        m.comparisons += 1

        if a[mid] <= a[mid + 1]:
            if record:
                record(
                    f"Skip merging indices {left} through {right}: already ordered.",
                    [mid, mid + 1],
                )
            return

        i = left
        j = mid + 1
        k = left

        while i <= mid and j <= right:
            m.comparisons += 1

            if a[i] <= a[j]:
                temp[k] = a[i]
                i += 1
            else:
                temp[k] = a[j]
                j += 1

            k += 1
            m.movements += 1

        while i <= mid:
            temp[k] = a[i]
            i += 1
            k += 1
            m.movements += 1

        while j <= right:
            temp[k] = a[j]
            j += 1
            k += 1
            m.movements += 1

        for p in range(left, right + 1):
            a[p] = temp[p]
            m.movements += 1

        if record:
            record(f"Merge indices {left} through {right}.", list(range(left, right + 1)))

    merge_sort_recursive(0, len(a) - 1)

    m.time_ns = time.perf_counter_ns() - start
    return m


# 4. SHELL SORT (HALVING GAPS)
def shell_sort(a, record=None):
    m = Metrics()
    start = time.perf_counter_ns()

    gap = len(a) // 2

    while gap > 0:

        for i in range(gap, len(a)):
            temp = a[i]
            j = i

            while j >= gap:
                m.comparisons += 1

                if a[j - gap] > temp:
                    a[j] = a[j - gap]
                    m.movements += 1
                    if record:
                        record(f"Shift {a[j]} across gap {gap}.", [j - gap, j])
                    j -= gap
                else:
                    break

            a[j] = temp
            m.movements += 1
            if record:
                record(f"Place {temp} at index {j} using gap {gap}.", [j])

        if record:
            record(f"Finish the pass with gap {gap}.", [])
        gap //= 2

    m.time_ns = time.perf_counter_ns() - start
    return m


# GENERATE DATASETS
def generate_array(n, array_type):
    a = [random.randint(0, 999) for _ in range(n)]

    if array_type == "sorted":
        a.sort()

    elif array_type == "reverse":
        a.sort(reverse=True)

    return a


# DISPLAY RESULTS
def display_results(name, result, m):
    print("\nAlgorithm:", name)
    print("Sorted array:", result)
    print("Comparisons:", m.comparisons)
    print("Movements:", m.movements)
    print("Swaps:", m.swaps)
    print("Execution time:", m.time_ns, "ns")
    print(f"Execution time: {m.time_ns / 1_000_000:.6f} ms")


# MAIN PROGRAM
def main():

    print("=== SORTING ALGORITHMS ===")
    print("1. Enter array manually")
    print("2. Generate random array")
    print("3. Generate sorted array")
    print("4. Generate reverse-sorted array")

    try:
        choice = int(input("Choose dataset: "))

        if choice not in range(1, 5):
            print("Invalid choice.")
            return

        n = int(input("Enter array size: "))

        if n < 0:
            print("Invalid size.")
            return

        if choice == 1:
            original = list(map(
                int,
                input(f"Enter {n} integers separated by spaces: ").split()
            ))

            if len(original) != n:
                print("You must enter exactly", n, "integers.")
                return

        else:
            array_types = {
                2: "random",
                3: "sorted",
                4: "reverse"
            }

            original = generate_array(n, array_types[choice])

        print("\nOriginal array:", original)

        print("\nChoose sorting algorithm:")
        print("1. Insertion Sort")
        print("2. Bubble Sort")
        print("3. Merge Sort")
        print("4. Shell Sort")
        print("5. Compare all algorithms")

        algorithm = int(input("Your choice: "))

        if algorithm not in range(1, 6):
            print("Invalid choice.")
            return

        algorithms = [
            ("Insertion Sort", insertion_sort),
            ("Bubble Sort", bubble_sort),
            ("Merge Sort", merge_sort),
            ("Shell Sort", shell_sort)
        ]

        for i, (name, function) in enumerate(algorithms):

            if algorithm != 5 and algorithm != i + 1:
                continue

            copy = original.copy()

            metrics = function(copy)

            display_results(name, copy, metrics)

    except ValueError:
        print("Please enter valid integers.")

    except MemoryError:
        print("Not enough memory for this dataset.")


ALGORITHMS = {
    "insertion": insertion_sort,
    "bubble": bubble_sort,
    "merge": merge_sort,
    "shell": shell_sort,
}


def trace_sort(original, algorithm):
    values = original.copy()
    steps = []

    def record(description, active):
        steps.append({
            "array": values.copy(),
            "description": description,
            "active": active,
        })

    record("Initial array.", [])
    ALGORITHMS[algorithm](values, record)
    record("Sorting completed.", [])
    return steps


if __name__ == "__main__":
    main()
