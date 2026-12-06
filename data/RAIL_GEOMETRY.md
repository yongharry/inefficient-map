# 지하철 표시용 선형

rail_geometry.json은 © OpenStreetMap contributors (ODbL 1.0) 자료를 가공한 지도 표시용 파일이다. [BBBike 서울 추출본](https://download.bbbike.org/osm/bbbike/Seoul/Seoul.osm.pbf)의 서버 수정일은 2026-11-28 UTC이다. [OSM 이용 조건](https://www.openstreetmap.org/copyright)

루트에서 기존 walking/local/Seoul.osm.pbf를 사용해 python -m experiments.rail_geometry 로 재구축한다. 경로 탐색 그래프에서 인접한 동일 노선 역 쌍이며 OSM route 관계에서도 연속된 stop인 경우만 사용한다. 해당 관계의 철도 way에 포함된 노드를 따라 연결하고 다른 stop을 가로지르는 후보는 제외한다. 사용한 관계 ID는 1호선 8691809, 2호선 2404374, 4호선 2718884, 6호선 4727111, 7호선 10727493이다. 양방향에 같은 대표 선형을 사용하므로 상·하행별 전용 선로 위치에는 차이가 있을 수 있다.

승강장 사이 환승과 출입구 접근부는 실내 도보 형상을 확인하지 못해 점선으로 표현한다. 표시용 선 길이는 표준 역간 거리·시간 계산에 사용하지 않는다.
