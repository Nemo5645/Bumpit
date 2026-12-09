## 액션 발판 및 무료 랜덤 선택 — 2026-11-17

기반은 `feature/gimmicks-on-main`과 로컬의 유료 리롤/Q 공 교체 변경이다.

### 진행 규칙

- 매 라운드 10종 중 서로 다른 3종을 뽑는다. 무료로 1개만 선택할 수 있다.
- 카드 후보는 카메라 이동, 공 교체, 상점 방문으로 다시 뽑히지 않는다. 다음 라운드/스테이지에서 갱신한다.
- 선택 후 보관함 화면으로 전환된다. 기존처럼 미배치 재고는 유지하고, 휠과 카드 클릭으로 배치할 종류를 바꾼다.
- 구슬 구매 한도 5개, 리롤 비용 5씩 증가, 구매한 빈칸 유지, Q 공 변경 규칙은 유지한다.

### 추가 장애물

| 카드 ID / 테이블 타입 | 종류 | 동작 |
|---|---|---|
| 7 / 8 | 대쉬 발판 | 화살표 방향(테이블 로컬 +X)으로 속도 1350. 발판마다 라운드당 3회, 원본·분열·복제 공이 횟수를 공유한다. 진입당 1회이며 위에 머무르는 동안 중복 소비하지 않는다. 점 3개로 남은 횟수를 표시하고 매 발사에 재충전한다. |
| 8 / 9 | 복사 판 | 보라색 게이트를 지나는 공을 복제한다. 사용 즉시 맵과 CellTypes에서 제거되며 철거권/재고를 반환하지 않는다. 다음 라운드에도 사라진 상태를 유지한다. 복제 공도 다른 복사 판을 사용할 수 있다. |
| 9 / 10 | 회전 발판 | 주황색 막대가 초당 90도로 회전하며 충돌하는 공을 반사한다. 기존 장애물처럼 다음 라운드/스테이지에 유지된다. |

### 구현 위치

- `BP_PinballTable`: `SetActionTile`, `DrawActionCell`, `ResetActionRound`, `ProcessActionBall`, `SpawnTileCopy`, `TickCopies`, `CopyHit`, `SpinnerHit`, `TickActionTiles`.
- `DashCharges[48]`, `ActionTypes[48]`, 공/셀별 `PadInside`, 이전 위치를 이용한 통과 검사로 빠른 공의 누락을 줄인다.
- `CopyBall00`~`47`은 필요할 때만 물리와 표시를 켜는 컴포넌트 풀이다. 한 라운드에 사용 가능한 복사 판 최대 48개(전체 셀 수)를 수용한다. 매 라운드 재사용하고 새 액터를 계속 생성하지 않는다.
- `CopyStates`: -3 미사용, -1 진행 중, -2 실패, 0~8 골. `CopyActiveCount`가 0이 되어야 정산한다. 각 복제 공의 충돌/골 점수는 한 번만 누적하고 구매 구슬 1개의 라운드로 함께 처리한다.
- 복제 공은 원본 재질/질량/속도와 현재 구슬의 점수 배율을 이어받는다. 복제 공 자체는 추가 분열공 효과를 재귀적으로 발동하지 않는다. 복사 판 연쇄 복제는 가능하다.
- `BP_BumpitHUD`: `EnsureObstacleOffers`, `ChooseOffer`, `ObstacleOffers`, `OfferStage`, `OfferRound`. `ChooseObstacle`도 실제 후보인지 확인하여 UI 우회를 막는다.
- 적용 도구 `Tools/apply_action_tiles.py` + `action_tile_offers.py`는 1회용 마이그레이션이다. 완료된 자산에 재실행하지 않는다.
- `Tests/action_tiles_playtest.py`는 실제 PIE에서 후보 유지/한 번 선택/대쉬 횟수/복사 소멸/연쇄 복사/정산 대기/다음 라운드 초기화를 확인한다. 테스트 전용 함수는 메모리에만 만들고 저장하지 않는다.

기존 자산 백업: `Bumpit/Saved/Backups/before_action_tiles_20261116`.

### 2026-11-18 검증

사용자 최종 확인: 지급 주기는 매 스테이지가 아닌 **매 라운드**이며, 랜덤 3개 중 무료 1개 선택이다. 액션 발판 PIE 테스트 통과: 실제 복제 공 범퍼 충돌, 양수 골 점수 합산, 모든 공의 종료 대기, 다음 라운드 재선택과 대쉬 재충전 포함. 기존 스테이지 진행/물리 분열공 회귀 테스트도 통과했다.


### 2026-12-07 대쉬 발판 외형: 겹화살표 3개

사용자 요청으로 대쉬 발판을 바닥에 깔린 겹화살표(셰브론) 3개로 바꿨다. 남은 횟수만큼 파란색, 쓴 만큼 앞(진행 방향) 화살표부터 초록색이 된다. 동작과 `DrawActionCell` 그래프는 바꾸지 않았다.

- `DrawActionCell`의 고정 위치·스케일을 그대로 쓰기 위해 메시를 각 컴포넌트 변환의 역으로 만든다. 생성기 `Tools/make_dash_chevrons.py` → `ArtSources/DashChevron/*.obj` → `/Game/Bumpit/Meshes/Dash/`.
- `DashBase` = `SM_DashOutline`(검은 테두리, `MI_Tile_DashBase`), `DashShaft` = `SM_DashChevronUsed`(초록 화살표 3개, `MI_Tile_Dash`, 대쉬 칸이면 항상 표시), `DashPip0~2` = `SM_DashChevron0~2`(파란 화살표, `MI_Tile_DashCharge`, 남은 횟수 > i일 때 표시). 파란 화살표가 초록 위에 겹쳐 보이다가 사라지면 초록이 드러난다. Pip2가 맨 앞 화살표다.
- `DashWingL/R`은 메시를 비워 표시하지 않는다.
- 레벨 `BumpitCell`의 `BP_PinballTable_C_0` 인스턴스에도 같은 메시를 지정했다.
- 색: 파랑 (0, 0.36, 0.81), 초록 (0.46, 0.79, 0.012), Glow 0.35. 테두리 (0.004, 0.004, 0.004).

### 2026-12-10 느린 공도 대쉬·복사 판 발동

- 증상: 발판 위를 지나가도 대쉬가 발동하지 않았다. 한 프레임에 40 밖에서 36 안으로 건너뛰는 빠른 공만 발동했다.
- 원인: `ProcessActionBall`은 매 프레임 `PadInside = 거리 < 40`으로 덮어쓰고, `PadInside`가 꺼져 있을 때만 발동했다(경로 < 36). 느린 공은 36~40 구간에서 `PadInside`부터 켜져 이후 중심을 지나도 발동하지 않았다.
- 수정: `PadInside = 거리 < 40 AND (PadInside OR 경로 < 36)`. 실제로 발동 반경에 닿았을 때 켜지고 40 밖으로 나가면 꺼진다. 가장자리에 멈춘 공이 매 프레임 소모하지 않는 기존 성질은 유지된다. 적용 스크립트 `Tools/apply_dash_hysteresis.py`(1회용, `apply_dash_reach.py` 다음에 실행).
- 확인: 중심에서 0/20/30 옆을 속도 150/400/1000으로 실제 물리로 굴려 모두 1회 발동. `dash_reach_playtest.py` 5개, `action_tiles_playtest.py` 88개 통과.

### 2026-12-10 공 트레일·범퍼별 충돌 이펙트
- 에셋: `Content/Bumpit/FX/` — `M_FX_Glow`(가산 발광, 인스턴스 커스텀 데이터 0=밝기, 1~3=색), `MI_FX_Trail`, `MI_FX_Ring`, `BP_BallTrail`, `BP_ImpactFX`.
- 트레일: 테이블 BeginPlay → `SpawnBallTrails`가 이름에 "Ball"이 든 컴포넌트(Ball, SplitBall, CopyBall00~47)마다 `BP_BallTrail`을 하나씩 만들고 Target을 지정. 트레일은 PostPhysics에서 공 위치 14개를 기록해 구 13개를 늘여 이음. 머리 굵기는 공 지름(약 19)에 맞춰 느릴 때 14, 빠를 때 19이고 꼬리로 갈수록 가늘어짐. 속도 200→1300 사이에서 굵기·밝기가 커지고 색이 파랑→주황. 굵기 상수는 TrailTick의 19.0·0.75·0.25. 공이 숨겨지거나 물리가 꺼지면 숨김, 150 이상 순간이동하면 기록을 비움.
- 충돌: `SpawnBumperHitFX`의 범퍼별 깜빡임 뒤에 `ImpactFXAt(Kind, ImpactPoint, ImpactNormal)` 호출. Kind 0 원형, 1/2 좌우 반사판, 3 폭발, 4 자석, 5 골드, 6 워프, 7 스피너. 종류별 색·고리 크기(자석은 줄어듦)·수명·불꽃 수/속도/방향은 `BP_ImpactFX`의 기본값 배열(ColR/G/B, RingFrom/To, Life, Sparks_0, SparkSpeed, DirBias, UpBias)에서 고침.
- 범퍼별 모양(같은 날 2차): 폭발을 뺀 모든 범퍼(원형·반사판·스피너·자석·골드·워프)는 고리 선 굵기 0.4배(폭발은 고리 2.1배까지, 불꽃 11개·속도 540·굵기 3.8로 조금 작게)(`RingThick`)·불꽃 굵기 2.5(`SparkWidth`)로 얇게. 골드는 고리 없이 납작한 원기둥 코인 24개(크기 9, 속도 430)가 위로 솟았다가 중력(`Gravity` -1300)으로 판 위에 떨어지며 반짝임(`Flicker`). 워프는 고리 없이 보라 입자 32개가 반지름 26·높이 50 기둥(굵기 4.5, 1.4초)(`SpawnRadius`/`SpawnHeight`)에 떠서 깜빡이고, 범퍼 쪽(충돌 지점)과 `ApplyGimmick`의 순간이동 직후 공이 도착한 위치 두 곳에 뿌림.
- 자석 당김 호: `BP_MagnetArcs`(테이블 BeginPlay의 `SpawnMagnetArcs`가 생성, 테이블 변수 `MagnetArcs`). `PullBall`에서 힘을 준 직후 `AddArcs(자석 위치, 공 위치, 1-거리/반경)`을 불러 자석을 중심으로 공 쪽을 향한 보라 호 3개를 공→자석 방향으로 흘려 그림(연하게, 세기 비례). 호 모양은 `M_FX_Glow` 커스텀 데이터 4(호 범위), 선 굵기 배율은 5번.
- 테스트: `Tests/fx_playtest.py` (19개 통과). action_tiles 88, gimmick 42, dash_reach 5도 통과.

### 2026-12-10 콤보 화면 흔들림 상한
- 전에는 50콤보 이상(마지막 단계 T4)에서 흔들림 배율 `1 + ShakeComboGrowth × (콤보 − 단계 시작)`이 끝없이 커졌음.
- `BumperShake`에서 이 배율을 `Min(배율, ShakeMaxScale)`로 자름. `ShakeMaxScale`은 예전 버전(3.5배 상한)에서 남아 쓰이지 않던 변수를 다시 연결한 것이고 기본값을 1.5로 바꿈. 각 단계의 기본 흔들림 크기(T0~T4 셰이크 에셋)는 그대로라 단계가 오르는 느낌은 유지됨.
- 테스트: `Tests/fx_playtest.py`에 80연속 타격 → 마지막 단계, 배율 = 1.5 검사 추가(21개 통과).
