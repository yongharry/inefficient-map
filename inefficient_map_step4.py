"""2호선 순환선에서 최단경로와 풍경 우선 대체 경로를 비교합니다.

Spyder에서 F5를 누르거나 python inefficient_map_step4.py로 실행합니다.
"""

from dataclasses import dataclass

from inefficient_map_step2 import clean_station_name, format_time, load_graph
from inefficient_map_step3 import load_scenery, score_path


@dataclass(frozen=True)
class Route:
    stations: tuple[str, ...]
    seconds: int
    distance_km: float
    score: int
    highlights: tuple[tuple[str, str, int, str], ...]


def recommend_routes(graph, scenery, start, end, extra_minutes, *, bonus=None):
    """최단경로와, 시간 한도 내에서 점수가 더 높은 대체 경로를 반환합니다."""
    if type(extra_minutes) is not int or extra_minutes < 0:
        raise ValueError("허용 추가 이동시간은 0 이상의 정수 분을 입력해 주세요.")
    if start not in graph or end not in graph:
        raise ValueError("지원하지 않는 역입니다. 2호선 본선 역을 입력해 주세요.")
    if start == end:
        raise ValueError("출발역과 도착역이 같습니다.")
    if any(len(edges) != 2 for edges in graph.values()):
        raise ValueError("2호선 본선 데이터는 하나의 순환선이어야 합니다.")

    routes = []
    for next_station, seconds, distance_km in graph[start]:
        stations = [start, next_station]
        visited = set(stations)
        while stations[-1] != end:
            previous, current = stations[-2:]
            next_station, edge_seconds, edge_km = next(
                edge for edge in graph[current] if edge[0] != previous
            )
            if next_station in visited:
                raise ValueError("출발역과 도착역이 같은 순환선에 연결되어 있지 않습니다.")
            stations.append(next_station)
            visited.add(next_station)
            seconds += edge_seconds
            distance_km += edge_km

        points, _, _, _, highlights = score_path(stations, scenery)
        if bonus is not None:
            points += bonus(stations)
        routes.append(Route(tuple(stations), seconds, round(distance_km, 2),
                            points, tuple(highlights)))

    if len(routes[0].stations) + len(routes[1].stations) != len(graph) + 2:
        raise ValueError("2호선 본선 데이터는 하나의 순환선이어야 합니다.")

    shortest, other = sorted(routes, key=lambda route: (route.seconds, -route.score, route.stations))
    time_limit = shortest.seconds + extra_minutes * 60
    if other.seconds <= time_limit and other.score > shortest.score:
        return shortest, other
    return shortest, None


def print_route(label, route):
    print(f"\n--- {label} ---")
    print("경로:", " → ".join(route.stations))
    print("표준 역간 소요시간 합계:", format_time(route.seconds))
    print(f"구간 거리 합계: {route.distance_km:.1f} km")
    print(f"풍경 점수(프로젝트 임시 기준): {route.score}점")
    for start, end, points, description in route.highlights:
        print(f"  - {start} → {end}: +{points}점 ({description})")


def main():
    try:
        graph = load_graph()
        scenery = load_scenery(graph)
    except (OSError, ValueError, TypeError, AttributeError) as error:
        print("데이터 파일을 읽지 못했습니다:", error)
        return

    print("=== 비효율 지도: 풍경 우선 대체 경로 (STEP 4) ===")
    print("서울 지하철 2호선 본선 / 표준 역간 시간에는 대기·지연이 반영되지 않습니다.")
    print("임시 풍경 점수는 지상 구간 +2점, 한강 횡단 추가 +8점입니다.")
    start = clean_station_name(input("출발역: "))
    end = clean_station_name(input("도착역: "))
    try:
        extra_minutes = int(input("허용 추가 이동시간(분): "))
    except ValueError:
        print("허용 추가 이동시간은 0 이상의 정수 분을 입력해 주세요.")
        return
    try:
        shortest, alternative = recommend_routes(graph, scenery, start, end, extra_minutes)
    except ValueError as error:
        print(error)
        return

    print_route("최단경로", shortest)
    if alternative is None:
        print(f"\n추가 {extra_minutes}분 이내에 최단경로보다 풍경 점수가 높은 대체 경로가 없습니다.")
        return

    print_route("풍경 우선 대체 경로", alternative)
    print("최단경로보다 추가되는 시간:", format_time(alternative.seconds - shortest.seconds))
    print(f"최단경로보다 높은 풍경 점수: +{alternative.score - shortest.score}점")


if __name__ == "__main__":
    main()
