# 비효율 지도

**[🌐 비효율 지도 웹에서 실행하기](https://inefficient-map.streamlit.app/)**

최단경로만 보면 놓치기 쉬운 한강 횡단이나 공원·수변 주변을 이동 경로에 담았습니다. 출발지와 도착지, 추가로 쓸 수 있는 시간을 입력하면 최단경로와 시간 한도 안에서 경관이 개선된 후보를 비교합니다.

## 시연

| 입력 | 최단경로 | 풍경 우선 경로 |
| --- | --- | --- |
| 지하철 강남 → 이대, 추가 1분 | 34분 37초 | 35분 |
| 보행 공릉역 → 돌곶이역, 추가 5분 | 35.81분 · 경관 9.72점 | 36.99분 · 경관 15.43점 |

![강남에서 이대까지 지하철 두 경로 비교](docs/demo/subway.png)

![공릉역에서 돌곶이역까지 보행 두 경로 비교](docs/demo/walking.png)

두 경로를 지도에 함께 표시합니다. 풍경 우선 경로가 있으면 기본으로 강조하고 비교 경로는 불투명도 50%로 표시합니다. 사이드바, 지도 클릭 또는 터치로 강조 경로를 바꿀 수 있습니다. 첫 검색과 **다시 보기**에서 약 3초 동안 이동 순서대로 경로가 그려집니다.

## 지원 범위와 평가 기준

- **지하철 · 역에서 선택** — 지도에서 역 마커를 클릭하거나 사이드바에서 역을 지정합니다. 1~9호선의 데이터 수록 구간에 걸쳐 호선별 역 노드 318개를 지원합니다. 여기에는 2호선 순환선과 수록 지선, 6호선 응암 단방향 순환, 9호선 개화–중앙보훈병원 일반열차가 포함됩니다. 일부 1·3·4·7호선의 타 운영기관 구간과 데이터 기준일 이후 연장 구간, 9호선 급행은 지원하지 않습니다. 예상시간은 역간 시간, 수록된 환승 보행시간과 승차당 대기 3분 가정을 사용합니다. 확인된 지상 구간은 2점, 한강 횡단은 추가 8점이며 미조사 구간은 따로 표기합니다. 노을·야경 보너스는 기존 2호선 순환선의 확인된 구간에 적용합니다. [철도 범위와 자료](data/RAIL_NETWORK.md) · [경관 근거](data/RAIL_SCENERY.md)
- **보행** — 노원구·도봉구·강북구·성북구·중랑구 내 대표 지점 또는 지도 좌표를 선택합니다. OSM 보행망과 시속 4.5km 가정을 사용합니다. 공원 20m, 녹지 15m, 수변 35m 이내의 보행 길이 비율을 각각 0.8, 0.6, 1.0으로 가중하고 전체 경로 길이에 대해 100점으로 정규화합니다. [보행 경관 산정과 구축 자료](walking/SCENERY.md)
- **지하철 · 지도에서 선택** — 같은 5개 구에서 도보 전용과 도보–지하철–도보 후보를 비교합니다. 상계·쌍문·공릉·먹골·돌곶이·상봉의 지정 출입구를 이용합니다. 도보 점수/100과 철도 구간 점수/10을 각각 해당 이동시간으로 가중하고 전체 시간으로 나눠 확인된 노출 점수를 계산합니다.

## 설치와 실행

Windows PowerShell에서 저장소 또는 소스 ZIP을 푼 프로젝트 폴더로 이동합니다. 검증 환경은 Python 3.14입니다.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r walking/requirements.txt
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
~~~

터미널이 출력하는 로컬 URL을 엽니다. 역을 선택하는 지하철 검색은 동봉된 철도 자료로 실행합니다. 패키지 설치, 지도 타일, Leaflet 및 웹 글꼴에는 인터넷 연결이 필요합니다.

### 보행 데이터 준비

보행 및 지하철의 **지도에서 선택**을 사용하려면 별도 터미널에서 다음 순서로 실행합니다.

~~~powershell
.\.venv\Scripts\python.exe -m walking.download
.\.venv\Scripts\python.exe -m walking.scenery_data
~~~

첫 명령은 BBBike 서울 OSM 추출본을 내려받아 5개 구 경계와 보행 그래프를 만들고, 둘째 명령은 경관 지물과 구간별 경관 캐시를 만듭니다. 결과는 `walking/local/`에 저장됩니다. 시연 데이터의 원본은 약 53 MB, 그래프는 약 91 MB, 경관 파일은 약 6 MB입니다. 다운로드 시점에 따라 크기와 경로 결과가 달라질 수 있으며 가공용 임시 공간과 수 분 이상의 처리 시간을 확보하세요.

기존 서울 OSM PBF를 사용하려면 첫 명령에 `--pbf "C:\data\Seoul.osm.pbf"`를 붙입니다. 그래프를 다시 만들면 경관 캐시도 다시 생성합니다. 앱이 이미 열려 있다면 **보행 데이터 다시 확인**을 눌러 새 파일을 읽습니다. [보행 데이터 절차와 명령행 예시](walking/SCENERY.md)

### 자동 테스트

일반 테스트와 실제 보행망 테스트를 별도 프로세스로 실행하면 메모리 사용량을 줄일 수 있습니다. 두 번째 명령은 위 데이터 준비를 마친 뒤 실행합니다.

~~~powershell
$modules = Get-ChildItem tests/test_*.py | Where-Object BaseName -ne test_walking | ForEach-Object { 'tests.' + $_.BaseName }
.\.venv\Scripts\python.exe -m unittest @modules tests.test_walking.TestWalking
.\.venv\Scripts\python.exe -m unittest tests.test_walking.TestDownloadedWalkingNetwork
~~~

## 데이터와 라이선스

- 소스코드는 **MIT**입니다. 개발·검증·문서 작업에 OpenAI Codex를 사용했습니다. [LICENSE](LICENSE)
- 철도 표준시간·환승 자료는 서울교통공사, 9호선 거리 자료는 국가철도공단에서 제공했습니다. 데이터별 이용 조건은 원 출처를 따릅니다. [철도 원자료와 변환 내역](data/RAIL_NETWORK.md)
- 철도 형상·역 좌표·보행망·경관 지물 및 지도는 © OpenStreetMap contributors입니다. OSM 데이터에는 ODbL 1.0이 적용됩니다. [OSM 저작권과 라이선스](https://www.openstreetmap.org/copyright) · [서울 추출본](https://download.bbbike.org/osm/bbbike/Seoul/) · [철도 형상 출처](data/RAIL_GEOMETRY.md)
- 주요 외부 프로젝트는 Streamlit·Astral(Apache-2.0), Folium·OSMnx(MIT), Leaflet(BSD-2-Clause), NetworkX(BSD-3-Clause), Galmuri(SIL OFL 1.1)입니다. Python 패키지 목록과 버전 범위는 의존성 파일에 있습니다. [기본 의존성](requirements.txt) · [보행 의존성](walking/requirements.txt) · [Galmuri](https://github.com/quiple/galmuri)

## 알려진 한계

배차·지연·막차를 실시간 반영하지 않습니다. 확보한 철도 형상은 실선, 역 좌표를 연결한 근사 형상은 점선으로 표시합니다. 경관 점수는 확인된 지상·수변·녹지 등의 지표이며 실제 조망, 날씨, 접근성 또는 야간 안전을 보장하지 않습니다. 추가시간 내에서 탐색한 후보를 비교하므로 모든 경로를 대상으로 한 최적해를 보장하지 않습니다. 지도 클릭 시 입력점과 보행 노드 사이의 거리 및 역내 출입시간은 예상시간에서 제외합니다.
