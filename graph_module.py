from collections import deque
from heapq import heappop, heappush
from random import randint, sample
from time import perf_counter_ns


ALGORITHMS = {
    "bfs": ("Breadth-First Search (BFS)", "O(V + E)", "O(V)"),
    "dfs": ("Depth-First Search (DFS)", "O(V + E)", "O(V)"),
    "dijkstra": ("Dijkstra's shortest path", "O((V + E) log V)", "O(V + E)"),
}


def make_graph(vertices, edges, directed):
    graph = {vertex: {} for vertex in vertices}
    for source, destination, weight in edges:
        if source not in graph or destination not in graph:
            raise ValueError("Every edge endpoint must be listed as a vertex.")
        if weight < 0:
            raise ValueError("Edge weights must be nonnegative.")
        if destination in graph[source]:
            raise ValueError(f"Duplicate edge between {source} and {destination}.")
        graph[source][destination] = weight
        if not directed:
            graph[destination][source] = weight
    return graph


def generate_graph(count, edge_count, directed):
    vertices = [str(index) for index in range(1, count + 1)]
    pairs = [
        (source, destination)
        for index, source in enumerate(vertices)
        for destination in (vertices if directed else vertices[index + 1:])
        if source != destination
    ]
    if edge_count > len(pairs):
        raise ValueError(f"This graph can have at most {len(pairs)} distinct edges.")
    return vertices, [(a, b, randint(1, 20)) for a, b in sample(pairs, edge_count)]


def bfs(graph, source, record=None):
    parents = {source: None}
    pending = deque([source])
    order = []
    examined = 0
    while pending:
        vertex = pending.popleft()
        order.append(vertex)
        if record:
            record(f"Take {vertex} from the front of the queue.", active=vertex, visited=vertex)
        for neighbor in graph[vertex]:
            examined += 1
            if neighbor not in parents:
                parents[neighbor] = vertex
                pending.append(neighbor)
                if record:
                    record(f"Discover {neighbor} from {vertex} and add it to the queue.",
                           active=vertex, edge=[vertex, neighbor], queued=neighbor)
            elif record:
                record(f"Skip {vertex} → {neighbor}. {neighbor} is already discovered.",
                       active=vertex, edge=[vertex, neighbor])
    return parents, order, examined, None


def dfs(graph, source, record=None):
    parents = {source: None}
    order = [source]
    stack = [(source, iter(graph[source]))]
    examined = 0
    if record:
        record(f"Visit {source} and push it onto the stack.", active=source, visited=source)
    while stack:
        vertex, neighbors = stack[-1]
        neighbor = next(neighbors, None)
        if neighbor is None:
            stack.pop()
            if record:
                record(f"Finish exploring {vertex} and pop it from the stack.", active=vertex)
            continue
        examined += 1
        if neighbor not in parents:
            parents[neighbor] = vertex
            order.append(neighbor)
            stack.append((neighbor, iter(graph[neighbor])))
            if record:
                record(f"Follow {vertex} → {neighbor} and push {neighbor} onto the stack.",
                       active=neighbor, edge=[vertex, neighbor], visited=neighbor)
        elif record:
            record(f"Skip {vertex} → {neighbor}. {neighbor} was already visited.",
                   active=vertex, edge=[vertex, neighbor])
    return parents, order, examined, None


def dijkstra(graph, source, destination, record=None):
    parents = {source: None}
    distances = {source: 0}
    pending = [(0, source)]
    order = []
    examined = 0
    while pending:
        distance, vertex = heappop(pending)
        if distance != distances[vertex]:
            continue
        order.append(vertex)
        if record:
            record(f"Settle {vertex} at distance {distance}.", active=vertex, visited=vertex)
        if vertex == destination:
            return parents, order, examined, distance
        for neighbor, weight in graph[vertex].items():
            examined += 1
            candidate = distance + weight
            if neighbor not in distances or candidate < distances[neighbor]:
                distances[neighbor] = candidate
                parents[neighbor] = vertex
                heappush(pending, (candidate, neighbor))
                if record:
                    record(f"Update the distance to {neighbor} to {candidate} via {vertex}.",
                           active=vertex, edge=[vertex, neighbor], queued=neighbor,
                           distance=[neighbor, str(candidate)])
            elif record:
                record(f"Keep the current distance to {neighbor}. The route via {vertex} costs {candidate}.",
                       active=vertex, edge=[vertex, neighbor])
    return parents, order, examined, None


def run_algorithm(graph, algorithm, source, destination, record=None):
    start = perf_counter_ns()
    if algorithm == "bfs":
        parents, order, examined, cost = bfs(graph, source, record)
    elif algorithm == "dfs":
        parents, order, examined, cost = dfs(graph, source, record)
    else:
        parents, order, examined, cost = dijkstra(graph, source, destination, record)
    path = []
    if destination in parents:
        vertex = destination
        while vertex is not None:
            path.append(vertex)
            vertex = parents[vertex]
        path.reverse()
    elapsed = perf_counter_ns() - start
    name, time, space = ALGORITHMS[algorithm]
    return {
        "name": name, "order": order, "path": path, "cost": cost,
        "examined": examined, "elapsed": elapsed, "time": time, "space": space,
    }


def graph_replay(graph, edges, directed, algorithm, source, destination):
    steps = []

    def record(message, **state):
        steps.append({"message": message, **state})

    initial = {"active": source}
    if algorithm != "dfs":
        initial["queued"] = source
    if algorithm == "dijkstra":
        initial["distance"] = [source, "0"]
    record(f"Start at {source}. The destination is {destination}.", **initial)
    result = run_algorithm(graph, algorithm, source, destination, record)
    path = result["path"]
    if path:
        message = "Path: " + " → ".join(path) + "."
        if result["cost"] is not None:
            message += f" Total cost: {result['cost']}."
    else:
        message = f"There is no path from {source} to {destination}."
    record(message, path=path)
    return {
        "kind": "graph", "nodes": list(graph), "directed": directed,
        "source": source, "destination": destination, "weighted": algorithm == "dijkstra",
        "edges": [[a, b, str(weight)] for a, b, weight in edges], "steps": steps,
    }
