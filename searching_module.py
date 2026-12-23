from dataclasses import dataclass
from time import perf_counter_ns


STRUCTURES = {
    "linear": "Linear Search",
    "hash": "Hash Table (Symbol Table)",
    "bst": "Binary Search Tree",
}


class LinearList:
    def __init__(self, keys):
        self.keys = list(keys)

    def apply(self, operation, key, value):
        if operation == "insert":
            self.keys.append(key)
            return "Inserted", len(self.keys) - 1, 0

        for index, existing in enumerate(self.keys):
            if existing == key:
                if operation == "delete":
                    del self.keys[index]
                    return "Deleted", index, index + 1
                return "Found", index, index + 1
        return "Not found", None, len(self.keys)

    def entries(self):
        return self.keys


class HashTable:
    """Integer keys and text values, with separate chaining for collisions."""

    def __init__(self, entries):
        self.buckets = [[] for _ in range(max(8, 2 * (len(entries) + 1) + 1))]
        for key, value in entries:
            self.apply("insert", key, value)

    def apply(self, operation, key, value):
        bucket = self.buckets[hash(key) % len(self.buckets)]
        for index, (existing, previous) in enumerate(bucket):
            if existing == key:
                if operation == "insert":
                    bucket[index] = (key, value)
                    return "Updated", value, index + 1
                if operation == "delete":
                    del bucket[index]
                    return "Deleted", previous, index + 1
                return "Found", previous, index + 1

        comparisons = len(bucket)
        if operation == "insert":
            bucket.append((key, value))
            return "Inserted", value, comparisons
        return "Not found", None, comparisons

    def entries(self):
        return [entry for bucket in self.buckets for entry in bucket]


@dataclass
class Node:
    key: int
    left: "Node | None" = None
    right: "Node | None" = None


class BinarySearchTree:
    def __init__(self, keys):
        self.root = None
        for key in keys:
            self.apply("insert", key, None)

    def apply(self, operation, key, value, record=None):
        parent = None
        side = "root"
        node = self.root
        comparisons = 0

        while node is not None:
            comparisons += 1
            if key == node.key:
                if record:
                    record(f"{key} matches {node.key}.", active=node.key)
                break
            parent = node
            side = "left" if key < node.key else "right"
            if record:
                relation = "less" if side == "left" else "greater"
                record(f"{key} is {relation} than {node.key}. Follow the {side} child.",
                       active=node.key, visited=node.key)
            node = getattr(node, side)

        if operation == "insert":
            if node is not None:
                return "Already present", key, comparisons
            setattr(parent if parent is not None else self, side, Node(key))
            return "Inserted", key, comparisons

        if node is None:
            return "Not found", None, comparisons
        if operation == "search":
            return "Found", key, comparisons

        if node.left is not None and node.right is not None:
            # Move the next larger node into the deleted node's position.
            successor = node.right
            if record:
                record(f"{key} has two children. Find its successor in the right subtree.",
                       active=node.key)
                record(f"Check {successor.key} for a smaller left child.", active=successor.key)
            if successor.left is not None:
                successor_parent = successor
                successor = successor.left
                while successor.left is not None:
                    if record:
                        record(f"Follow the left child of {successor.key}.", active=successor.key,
                               visited=successor.key)
                    successor_parent = successor
                    successor = successor.left
                successor_parent.left = successor.right
                successor.right = node.right
            if record:
                record(f"Use {successor.key}, the smallest key in the right subtree.",
                       active=successor.key)
            successor.left = node.left
            replacement = successor
        else:
            replacement = node.left if node.left is not None else node.right
            if record:
                message = (f"Replace {key} with its child {replacement.key}."
                           if replacement is not None else f"Remove the leaf {key}.")
                record(message, active=node.key)
        setattr(parent if parent is not None else self, side, replacement)
        if record:
            record(f"{key} was removed. The tree below shows the new structure.",
                   active=replacement.key if replacement is not None else None, final=True)
        return "Deleted", key, comparisons

    def entries(self):
        # Preorder recreates the exact shape when the form submits the tree again.
        if self.root is None:
            return []
        keys = []
        stack = [self.root]
        while stack:
            node = stack.pop()
            keys.append(node.key)
            if node.right is not None:
                stack.append(node.right)
            if node.left is not None:
                stack.append(node.left)
        return keys

    def diagram(self):
        nodes = []
        stack = [(self.root, None, 0)]
        while stack:
            node, parent, depth = stack.pop()
            if node is not None:
                nodes.append({"id": node.key, "parent": parent, "depth": depth})
                stack.append((node.right, node.key, depth + 1))
                stack.append((node.left, node.key, depth + 1))
        return nodes


def tree_replay(keys, operation, key):
    tree = BinarySearchTree(keys)
    before = tree.diagram()
    initial = f"Start at the root for {operation} with key {key}." if before else "The tree is empty."
    steps = [{"message": initial}]

    def record(message, **state):
        steps.append({"message": message, **state})

    status, _, _ = tree.apply(operation, key, None, record)
    messages = {
        "Inserted": f"Insert {key} in the open position.",
        "Found": f"Found {key} in the tree.",
        "Already present": f"{key} is already present. The tree stays the same.",
        "Not found": f"The search reached an empty branch. {key} is absent.",
    }
    if status != "Deleted":
        record(messages[status], active=key, final=True)
    return {"kind": "tree", "before": before, "after": tree.diagram(), "steps": steps}


def run_operation(structure, entries, operation, key, value):
    if structure == "linear":
        data = LinearList(entries)
        cost = "Amortized O(1)" if operation == "insert" else "O(n) worst case"
    elif structure == "hash":
        data = HashTable(entries)
        cost = "O(1) expected, O(n) worst case"
    else:
        data = BinarySearchTree(entries)
        cost = "O(h), O(n) worst case"

    started = perf_counter_ns()
    status, detail, comparisons = data.apply(operation, key, value)
    elapsed = perf_counter_ns() - started
    return data.entries(), {
        "status": status,
        "detail": detail,
        "comparisons": comparisons,
        "elapsed": elapsed,
        "time": cost,
        "space": "O(n)",
    }
