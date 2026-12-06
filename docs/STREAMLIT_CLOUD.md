# Streamlit Community Cloud 배포

| 설정 | 값 |
| --- | --- |
| Repository | `yongharry/inefficient-map` |
| Branch | `deploy/streamlit-cloud` |
| Main file path | `streamlit_app.py` |
| Advanced settings → Python | `3.12` |

Community Cloud는 저장소 루트의 `requirements.txt`를 읽습니다. 루트 파일이 `walking/requirements.txt`도 불러옵니다. 로컬 실행 명령도 `python -m pip install -r requirements.txt`, `python -m streamlit run streamlit_app.py`입니다.

## 보행 데이터 공개 순서

1. 배포 변경을 검토하고 승인 후 `deploy/streamlit-cloud`를 GitHub에 올립니다.
2. GitHub Releases에서 태그 `walking-data-20261205`를 새로 만들고 배포 브랜치를 대상으로 지정합니다. 공개 Release에 로컬 `dist/walking-data-20261205.zip`을 **같은 이름 그대로** 첨부합니다. 압축은 6,581,958바이트이며 SHA-256은 `922209a754dbbc336c219cf5fc7a67b08b641c6c9ac536f4390a3be6edf9ff9c`입니다.
3. 로그아웃한 상태에서 [Release Asset 주소](https://github.com/yongharry/inefficient-map/releases/download/walking-data-20261205/walking-data-20261205.zip)를 열어 다운로드와 해시를 확인합니다. 그 뒤 위 설정으로 앱을 배포합니다.
4. 클라우드에서 보행을 처음 열어 데이터 설치가 완료될 때까지 기다립니다. 공릉역 → 돌곶이역과 강남 → 이대를 계산하고, 클라우드 로그에서 메모리 제한이나 다운로드 오류가 발생하는지 확인합니다.

앱은 `walking/local/`에 로컬 데이터 네 파일이 있으면 이를 사용합니다. 그 외에는 [배포 매니페스트](../walking/cloud_data_manifest.json)의 고정 버전을 요청합니다. ZIP 크기와 SHA-256을 확인한 뒤 네 파일을 임시 디렉터리에 풀고 완성된 디렉터리만 캐시로 공개합니다. 캐시가 사라지면 같은 버전을 다시 받습니다. 다운로드 실패 시 보행 화면에는 다시 확인 버튼이 표시되고 역 선택 방식의 지하철 검색은 계속 사용할 수 있습니다. 같은 바이트의 공개 미러가 필요하면 실행 환경 변수 `WALKING_DATA_URL`로 주소만 바꿀 수 있습니다. 기본 GitHub Asset에 접근하는 데 토큰은 필요 없습니다.

Asset은 2026-12-05 BBBike 서울 추출본에서 가공한 그래프, 경관 간선, 행정 경계, 경관 지물과 데이터 고지문을 담습니다. 원본 PBF는 포함하지 않습니다. 그래프와 경관 캐시의 일치 여부는 앱에서 그래프 SHA-256으로 추가 확인합니다. 데이터 © OpenStreetMap contributors, ODbL 1.0. [OSM 저작권](https://www.openstreetmap.org/copyright) · [보행 데이터 구축](../walking/SCENERY.md)
