# определить целую часть длины кратчайшего пути из вершины 1 в вершину 100 (алгоритм Дейкстры)
from heapq import heappop,heappush

Max_Nodes_Count = 100_000
INF = 10_100 * 200 + 1.0
Node_Start =  1
Node_Finish = 100

with open('23-03.txt') as f: edges = [str(x).strip().split() for x in f]

graph = {}
for edge in edges:    
    if int(edge[0]) in graph: graph[int(edge[0])] += [(int(edge[1]),float(edge[2]))]
    else: graph[int(edge[0])] = [(int(edge[1]),float(edge[2]))]

    if int(edge[1]) in graph: graph[int(edge[1])] += [(int(edge[0]),float(edge[2]))]
    else: graph[int(edge[1])] = [(int(edge[0]),float(edge[2]))]

distance_from_start = [INF] * Max_Nodes_Count
distance_from_start[Node_Start] = 0
nodes_queue = [(distance_from_start[Node_Start],Node_Start)]

while nodes_queue:
    current_dist_from_start,current_node = heappop(nodes_queue)
    if current_dist_from_start > distance_from_start[current_node]: continue

    for node,weight in graph[current_node]:
        new_dist_from_start = current_dist_from_start + weight
        if new_dist_from_start < distance_from_start[node]:
            distance_from_start[node] = new_dist_from_start
            heappush(nodes_queue,(distance_from_start[node],node))
            
print(distance_from_start[Node_Finish])
