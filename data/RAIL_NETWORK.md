# 통합 철도 그래프 자료

- `rail_metro_240810.csv`는 [서울교통공사 역간거리 및 소요시간 OA-12034](https://data.seoul.go.kr/dataList/OA-12034/S/1/datasetView.do)의 240810 CSV를 초·미터 단위로 변환했다. 2호선 본선은 기존 파일을 사용한다. 성수·신도림에서 지선을 분리하고, 5호선 둔촌동의 이전 역을 강동으로 지정했다. 6호선 응암→역촌→불광→독바위→연신내→구산→응암은 단방향이다.
- `rail_transfers_20250331.csv`는 [서울교통공사 환승거리·시간 OA-13290](https://data.seoul.go.kr/dataList/OA-13290/S/1/datasetView.do)의 2025-03-31 CSV에서 1~9호선 간 환승을 변환했다. 양쪽 역이 지원될 때 적용한다. 한쪽 방향 값만 있으면 역방향에도 같은 값을 쓴다. 노선 변경 시 대기 3분을 더하며, 같은 호선 지선의 배차와 열차 변경 대기는 모델에 포함하지 않는다.
- `rail_nine_local.csv`의 시간은 [서울교통공사 열차운행시각표 OA-22522](https://data.seoul.go.kr/dataList/OA-22522/F/1/datasetView.do)의 2025-09-30 평일 일반열차(GUBHANG=0)에서 열차·방향별 인접 역의 출발→도착 시간 차를 구한 하위 중앙값이다. 거리는 [국가철도공단 수도권9호선 역간거리 15041298](https://www.data.go.kr/data/15041298/fileData.do)의 2026-06-30 CSV에서 개화부터 정렬된 행의 다음 역까지 거리를 썼다.
- `rail_station_extension.json`은 기존 로컬 서울 OSM 추출본의 지하철 노선 관계 정차점 좌표다. 기존 철도 선형이 없는 역간은 두 역 좌표를 개략 점선으로 잇는다. © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright).

1·3·4·7호선 중 위 운행자료 범위 밖의 운영기관 구간 및 이후 연장 구간은 일부 미지원이다. 9호선 급행과 시간표 기반 승차 대기는 미지원이다.
