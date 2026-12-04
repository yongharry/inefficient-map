# 풍경 우선 보행 경로

Windows PowerShell 또는 Anaconda Prompt에서 저장소 루트로 이동한 뒤 실행합니다.

```powershell
python -m pip install -r walking/requirements.txt
python -m walking.download
python -m walking.scenery_data
python -m walking.scenic --example campus --extra 0 5 10 15 --map walking/local/maps/scenic-campus.html
python -m walking.scenic --example cross-district --extra 0 5 10 15 --map walking/local/maps/scenic-cross-district.html
```

`--start 위도 경도 --end 위도 경도`로 다른 출발·도착점을 지정할 수 있습니다. `--easy`는 최단·풍경 경로 모두에서 계단과 `hiking` 초과 난이도 태그가 있는 구간을 제외합니다. 난이도 태그가 없는 구간의 안전과 접근성은 확인이 필요합니다. HTML에는 마지막으로 입력한 시간 한도의 결과가 포함됩니다.

## 데이터와 점수

기존 [BBBike 서울 OSM 추출본](https://download.bbbike.org/osm/bbbike/Seoul/Seoul.osm.pbf)과 5개 구의 합친 행정경계를 재사용합니다. OSM 지물의 ID와 실제 선·면은 `walking/local/scenery_features.geojson`에, 각 보행 구간의 범주별 인접 비율과 원본·그래프 해시는 `walking/local/scenery_edges.json`에 기록합니다. 보행 그래프를 다시 만들면 경관 데이터도 다시 가공해야 합니다. 원본과 가공 파일은 로컬 캐시에 저장됩니다. 지도에서 배경 타일을 보려면 인터넷 연결이 필요합니다. 데이터 © OpenStreetMap contributors, ODbL 1.0. [OpenStreetMap 출처 및 이용 조건](https://www.openstreetmap.org/copyright)

공원·정원·자연보호구역 경계 20m, 숲·초지 등 녹지 경계 15m, 하천·수역 형상 주변 35m를 대상으로 EPSG:5179에서 보행 구간과의 겹침 길이를 계산합니다. 같은 범주에서 겹치는 지물은 합쳐 한 번만 계산합니다. 범주별 인접 거리 비율에 공원 0.8, 녹지 0.6, 수변 1.0을 적용하고 가중치 합으로 나눈 뒤 100을 곱합니다. 범주 간 겹침은 각 범주의 인접성으로 반영합니다. 점수는 전체 경로 길이로 정규화하며, 같은 밀도로 더 오래 걷는 경로에는 가점을 주지 않습니다. 담장, 입구, 시야, 실제 접근 가능성은 측정하지 않습니다.

최단거리를 먼저 계산하고, 최단거리와 허용 추가시간으로 정한 거리 한도 안에 들어갈 수 있는 노드만 후보 탐색에 사용합니다. 거리와 경관을 서로 다르게 반영한 가중치로 다익스트라를 최대 12회 실행합니다. 단순 경로만 사용하고 실제 총거리와 점수를 다시 계산해 거리 한도를 초과하거나 점수가 개선되지 않는 후보를 제외합니다. 이 방식은 탐색한 후보 안에서만 비교하므로 전역 최적해를 보장하지 않습니다.
