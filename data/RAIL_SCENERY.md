# 확장 철도 경관과 운행 자료

data/rail_extension.csv의 metro240810은 [서울교통공사 역간거리 및 소요시간](https://data.seoul.go.kr/dataList/OA-12034/S/1/datasetView.do) 240810 원본의 전역→현재역 값이다. 1호선 서울역–남영–용산–노량진은 [서울연구원 연구 보고서 표 2-3](https://www.si.re.kr/sites/default/files/2017-BR-18.pdf#page=25)의 역간거리와 차내시간(2.5·2.0·3.0분)을 사용했다. 별도 소요시간 열과 중복 합산하지 않는다. 일반열차 양방향 대표값이며 최신 시각표와 다를 수 있다.

- S1 [서울시의회 지상철도 현황 표](https://ms.smc.seoul.kr/attach/record/SEOUL/appendix/a11/A0064868.pdf#page=55). 4호선 창동–당고개·이촌–동작 및 7호선 건대입구–청담 구간. 역간에 지상 전환부가 있으면 일부가 지상임을 의미한다.
- S2 [국가종합전자조달 한강철교 공사 자료](https://www.g2b.go.kr/pn/pnp/pnpe/UntyAtchFile/downloadFile.do?bidPbancNo=R26BK01862958&bidPbancOrd=001&fileSeq=9&prcmBsneSeCd=07). 경부선 용산–노량진 간 한강철교.
- S3 [서울시 동작대교 안내](https://culture.seoul.go.kr/night/sub/viewSpot/view.do?viewId=72).
- S4 [서울교통공사 청담대교 영상](https://www.youtube.com/watch?v=edpYCWUp4gI). 자양은 구 뚝섬유원지. 건대입구–자양은 지상만, 자양–청담은 한강 횡단까지 반영한다.
- S5 [OSM 6호선 관계 4727111](https://www.openstreetmap.org/relation/4727111). 로컬 추출본의 선로 way 7개 모두 tunnel=yes. 현재 지원한 두 역간만 조사 완료 0점으로 분류했다.
- [건대입구 환승 통로 도면](https://www.g2b.go.kr/pn/pnp/pnpe/UntyAtchFile/downloadFile.do?bidPbancNo=R26BK01512525&bidPbancOrd=001&fileSeq=6&prcmBsneSeCd=07). 건대입구 2↔7, 서울역 1↔4, 동대문역사문화공원 2↔4 환승은 기존 시범 정책의 보행 4분, 재승차 대기 3분을 적용한다.

통합 추천은 시간 비용 순 단순 경로 최대 128개 중 같은 역 재방문 및 같은 노선 재승차를 제외하고 확인된 점수의 개선을 비교한다. 미평가 구간 수를 별도로 표시한다. 2호선 역끼리 선택하면 기존 순환선 두 방향 비교를 유지한다. OSM geometry는 기존 재구축 스크립트로 다시 생성해 전체 94개 역간의 노선·정차 순서를 대조했다.
