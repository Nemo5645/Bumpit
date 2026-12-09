# Bumpit 업데이트 및 개발 인수인계

작성일: 2026-11-14

## 1. 먼저 확인할 내용

- 엔진: **Unreal Engine 5.8**. 이번 작업 환경에서는 5.8.4 사용.
- 프로젝트: `Bumpit/Bumpit.uproject`
- 실행 맵: `/Game/Bumpit/Maps/BumpitCell`
- 기반 브랜치/커밋: `movement_fix` / `3c8c394`
- **런타임 로직은 Blueprint 기반**이다. 이번 변경을 위해 C++ 모듈을 추가하지 않았다.
- 변경 사항은 `.uasset`에 적용되어 있다. 게임을 실행하려고 `Tools`의 마이그레이션 스크립트를 다시 실행할 필요는 없다.
- 이번 업데이트는 아래 Blueprint, 머티리얼, 테스트, 도구 파일과 이 문서를 함께 묶어 `main`에 반영하는 버전이다. 실제 체크아웃의 브랜치·커밋·미커밋 변경 여부는 `git status`와 `git log -1`로 확인한다.

## 2. 이번에 바뀐 게임 진행

기존의 고정 4라운드 + 장애물 구매 구조를 **구슬 구매 수에 따라 라운드 수가 결정되는 구조**로 변경했다.

1. 스테이지 시작 준비 단계에서 상점의 구슬을 구매한다.
2. 종류와 관계없이 스테이지당 최대 5개까지 구매할 수 있다.
3. 매 라운드 시작 전에 장애물 3종 중 하나를 무료로 선택한다.
4. 선택한 장애물을 보관함에서 꺼내 빈 육각 칸에 배치하고 구슬을 발사한다.
5. 구매 순서대로 구슬을 사용한다. 구슬 1개가 라운드 1회에 해당한다.
6. 구매한 구슬을 모두 사용하면 기존 목표 점수에 따라 스테이지 클리어/실패를 판정한다.
7. 클리어하면 철거권 2개를 지급하고 다음 스테이지 준비 단계로 이동한다.

### 준비 단계와 라운드 사이의 차이

| 동작 | 스테이지 첫 발사 전 | 같은 스테이지의 다음 라운드 준비 | 공이 이동 중 |
| --- | --- | --- | --- |
| 구슬 구매 | 가능, 합계 최대 5개 | 불가 | 불가 |
| 상점 리롤 | 가능, 무료 | 불가 | 불가 |
| 해당 라운드 장애물 무료 선택 | 1회 | 1회 | 불가 |
| 보관함 장애물 배치 | 선택을 마친 후 가능 | 선택을 마친 후 가능 | 불가 |
| 철거권 사용 | 가능 | 불가 | 불가 |

장애물은 원형 범퍼, 왼쪽 반사판, 오른쪽 반사판의 3종이다. 선택은 라운드당 한 번만 가능하다. 선택한 장애물을 반드시 배치해야 발사되는 구조는 아니며, 사용하지 않은 보관함 재고는 유지된다. 따라서 빈 배치 칸이 없어도 라운드를 진행할 수 있다.

목표 점수를 일찍 달성해도 남은 구매 구슬을 모두 사용해야 스테이지가 종료된다. 실패 시에는 클리어 철거권을 지급하지 않는다.

## 3. 구슬 종류와 현재 밸런스

구슬 종류는 정수 ID로 구매 목록과 상점에 저장한다. **기존 ID의 의미를 바꾸지 말 것.**

| ID | 종류 | 가격 | 효과 |
| --- | --- | --- | --- |
| 0 | 일반공 | 3 | 기본 질량·발사 속도·점수 |
| 1 | 범퍼 강화공 | 5 | 범퍼 충돌로 얻는 점수만 2배 |
| 2 | 분열공 | 5 | 플레이 영역의 첫 벽/범퍼 반사 때 공 2개로 분열 |
| 3 | 무거운 공 | 4 | 기본 질량의 2배, 발사 속도 85% |
| 4 | 가벼운 공 | 4 | 기본 질량의 0.5배, 발사 속도 115% |

무거운 공과 가벼운 공은 크기나 기본 점수 배율을 바꾸지 않는다. `SetMassScale`로 물리 질량을 변경하고 발사 속도에 별도 계수를 적용한다. 중력 가속도를 변경한 것은 아니다. 다음 구슬을 준비할 때 질량·속도·외형을 다시 설정하여 이전 구슬의 효과가 남지 않도록 했다.

### 점수 계산

정상 골인한 개별 공의 현재 점수는 다음과 같다.

```text
(100 + 범퍼 충돌 횟수 × 25 × 범퍼 강화 계수) × 골인 레인 배율

범퍼 강화 계수: ID 1이면 2, 나머지는 1
실패/이탈한 개별 공: 0점
분열된 라운드: 원래 공 점수 + 추가 공 점수
```

범퍼 강화공은 기본 100점을 두 배로 만들지 않는다. 밸런스를 수정할 때 `ScoreBall`, `RoundScore`, `LiveBallScore`를 함께 확인해야 한다. 현재 실제 정산 함수의 100·25 상수와 실시간 표시용 `BaseBallScore`·`ScorePerHit` 변수가 분리되어 있어, 표시 변수만 바꾸면 정산과 화면이 달라질 수 있다.

### 분열공 처리

- 발사 레일을 벗어난 뒤의 측면 반사에서 한 번만 분열한다. 바닥 접촉은 분열 조건에서 제외한다.
- `SplitBall`은 별도의 실제 물리 컴포넌트다. 추가 공이 다시 분열하지 않는다.
- 원래 공과 추가 공의 충돌 횟수, 속도, 종료 상태, 골인 레인을 각각 추적한다.
- 두 공이 모두 끝날 때까지 같은 라운드를 유지한다. 먼저 끝난 공은 정지·숨김 처리한다.
- 두 공을 합쳐 구매 구슬 1개만 사용한다. 중복 정산 및 조기 정산을 막는 검사가 있다.
- 추가 공이 멈춰 진행되지 않는 경우 재가속하는 복구 로직이 있다. 이 처리는 라운드 시간 초과가 아니다.

## 4. 상점과 리롤 — 유지해야 할 요구사항

**구매한 칸은 리롤해도 비어 있어야 한다.** 이는 사용자가 명시한 요구사항이다.

- 상점은 5칸이다. 각 칸은 ID 0~4 중 독립적으로 추첨한다.
- 같은 구슬이 여러 칸에 나와도 정상이다. 중복 제거 또는 종류별 고정 진열을 하지 않는다.
- 구입이 성공한 칸은 `-1`로 바꾸고 빈칸으로 표시한다.
- 무료 리롤은 값이 0 이상인, 아직 구매하지 않은 칸만 재추첨한다.
- 이미 구매한 구슬의 종류, 수량, 발사 순서는 리롤의 영향을 받지 않는다.
- 잔액 부족이나 잘못된 입력으로 구매가 실패하면 상품 칸을 비우지 않는다.
- 모든 칸을 구매한 뒤 리롤해도 상점은 비어 있다. 구매 한도를 넘을 수 없다.
- 다음 스테이지에서만 5칸 전체를 다시 채운다. 같은 스테이지의 다음 라운드에서는 재입고하지 않는다.
- 첫 발사 이후에는 상점에 다시 가더라도 구매와 리롤이 막힌다.

UI 구매 이벤트는 **`PurchaseOffer(Slot)`**을 사용한다. `Purchase(Type)`는 종류를 직접 받아 구매 목록에 넣는 내부 처리이며 상점 칸을 소진하지 않는다. UI에서 이 함수를 직접 호출하면 빈칸 유지 규칙을 우회하게 된다. 일부 자동 테스트에서는 종류별 동작 검증을 위해 내부 함수를 직접 호출한다.

## 5. 철거권

- 스테이지 클리어마다 2개 지급하며 미사용분은 누적한다.
- 다음 스테이지 첫 발사 전, 설치된 장애물에 우클릭하면 1개를 사용한다.
- 첫 발사 이후에는 남은 철거권이 있어도 그 스테이지에서는 사용할 수 없다.
- 빈칸이나 유효하지 않은 칸을 클릭하면 차감하지 않는다.
- 철거한 장애물을 보관함으로 반환하지 않는다. 무료 회수·재배치로 철거권을 우회하지 않도록 처리했다.
- 스테이지 전환 시 장애물 자동 파괴와 기존 고정 칸 잠금 흐름은 현재 진행 경로에서 사용하지 않는다. 기존 `BreakSection` 등 일부 그래프가 남아 있어도 다시 연결하지 않도록 주의한다.

## 6. 주요 파일과 담당 기능

Blueprint 경로의 공통 접두사는 `/Game/Bumpit/Blueprints/`다.

| 자산 | 담당 기능 / 주요 함수 |
| --- | --- |
| `BP_BumpitHUD` | 입력과 화면, 구매, 장애물 선택·배치, 발사·정산 연결 |
| `BP_RoundRules` | 스테이지 규칙, 구매 목록, 상점 추첨, 점수 계산, 철거권 |
| `BP_PinballTable` | 실제 구슬·범퍼 물리, 발사, 반사, 분열, 두 공 종료 판정 |

### BP_BumpitHUD

- `PurchaseOffer`, `Purchase`, `RerollShop`: 상점 입력과 구매 검증.
- `ChooseObstacle`, `EditCell`: 라운드 선택 보상, 배치 및 철거권 사용.
- `RefreshBall`: 다음 공 종류를 구매 목록에서 읽고 머티리얼·질량·발사 속도 계수 적용.
- `StartRound`, `Settle`, `NextStage`: 발사와 결과 처리. `NextStage`는 이름과 달리 **같은 스테이지의 다음 라운드 이동에도 사용**한다.
- `PointerInput`, `DrawShop`: 상점 클릭 영역과 그림. 화면을 수정할 때 둘을 함께 맞춘다.
- `DrawTable`, `DrawSlot`: 구슬 이름·철거권·장애물 무료 선택 표시.
- `Stock`: 선택 보상으로 받은 장애물 재고. `CellTypes`: 보드의 설치 상태.

`Phase`는 `0=준비`, `1=공 이동`, `2=결과`, `3=클리어/실패 등 연출 중`으로 사용한다. `Station`은 `0=방`, `1=테이블`, `2=상점`, `3=결과 단말`이다.

### BP_RoundRules

| 변수 | 의미 |
| --- | --- |
| `CurrentRound` | 기존 이름 유지. 현재는 스테이지 번호 역할 |
| `MaxBalls` | 현재 스테이지에서 구매한 공 수. 고정 상한 5를 뜻하는 변수가 아님 |
| `BallsUsed` | 현재 스테이지에서 종료한 라운드 수 |
| `BallQueue` | 구매 순서대로 저장한 구슬 ID 목록 |
| `ActiveBallType` | 준비 중이거나 발사한 구슬 ID |
| `StageStarted` | 해당 스테이지에서 첫 발사를 시작했는지 여부 |
| `ChoicePending` | 이번 라운드의 무료 장애물 선택이 남았는지 여부 |
| `RemovalTickets` | 사용 가능한 철거권 잔여 수량 |
| `ShopOffer0` ~ `ShopOffer4` | 각 상품 칸. `-1=구매하여 빈칸`, `0~4=상품 ID` |
| `State` | `0=진행`, `1=클리어`, `2=실패` |

주요 함수: `BallName`, `BallDescription`, `BallCost`, `OfferType`, `ResetShop`, `RerollOffers`, `SellOffer`, `ScoreBall`, `BallScoreMultiplier`, `LiveBallScore`, `RecordBall`, `AdvanceRound`.

상점 최초 생성은 `StartRun → ResetShop`, 새 스테이지 재입고는 `AdvanceRound → ResetShop`에서 연결한다.

### BP_PinballTable

- `Ball`, `SplitBall`: 원래 공과 분열된 추가 공.
- `WeightSpeedScale`: 발사 속도 계수. 일반/기존 특수공 1, 무거운 공 0.85, 가벼운 공 1.15.
- `SplitSpawned`, `PrimaryDone`, `SplitDone`: 분열 및 종료 상태.
- `PrimaryLane`, `SplitLane`, `Hits`, `SplitHits`, `IncomingVelocity`, `SplitVelocity`: 개별 공 결과와 물리 상태.
- `MaybeSplit`, `ReflectBumper`, `CheckBall`, `RescueSplitBall`, `Launch`, `ResetBall`, `StopBall`: 주요 수정 함수.
- `CheckBall`의 `-1`은 라운드 진행 중이다. 이탈 결과 `-2`와 혼동하지 않는다. 분열한 경우 두 공이 끝나기 전에는 `-1`을 반환한다.
- `ReflectBumper`에는 대상 공과 속도를 받는 `TargetBall`, `VelocityIn` 인자가 추가되어 있다.

### 머티리얼 이름 주의

추가 머티리얼은 `Bumpit/Content/Bumpit/Materials/`에 있다.

| 자산 | 현재 용도 |
| --- | --- |
| `MI_Ball_Score` | 범퍼 강화공 |
| `MI_Ball_Demolition` | **분열공**. 초기 임시 구현의 파일명이 남아 있으나 현재 철거공 기능은 없음 |
| `MI_Ball_Heavy` | 무거운 공 |
| `MI_Ball_Light` | 가벼운 공 |

에셋 이름을 정리하려면 에디터에서 참조를 함께 갱신한다. 탐색기에서 `.uasset` 파일명만 바꾸지 않는다.

## 7. 테스트와 실행 방법

에디터를 닫고 저장한 뒤 프로젝트 루트에서 아래처럼 실행한다. 테스트는 실제 맵의 PIE GameMode/HUD를 사용하며 완료 후 테스트용 에디터를 종료한다.

```powershell
$editorExe = 'C:/Program Files/Epic Games/UE_5.8/Engine/Binaries/Win64/UnrealEditor.exe'
$projectFile = (Resolve-Path './Bumpit/Bumpit.uproject').Path
$testFile = (Resolve-Path './Bumpit/Tests/weighted_shop_playtest.py').Path
& $editorExe $projectFile "-ExecutePythonScript=$testFile" -unattended -culture=en
```

분열 등 물리·렌더링 검증에서는 `-nullrhi`를 사용하지 않는 것을 권장한다. 테스트별 결과 파일의 `passed`와 `message`를 확인하고 로그의 Blueprint Runtime Error도 확인한다.

| 테스트 | 검증 범위 | 결과 파일 |
| --- | --- | --- |
| `Bumpit/Tests/ball_progression_playtest.py` | 구매량별 라운드, 무료 선택 중복 방지, 철거권, 점수 배율, 실제 충돌 분열과 두 공 종료 대기 | `Bumpit/Saved/Tests/ball_progression.json` |
| `Bumpit/Tests/weighted_shop_playtest.py` | 5칸 추첨, 중복 등장, 구매 칸의 리롤 유지, 구매 실패 처리, 재입고, 한도, 실제 질량·발사 속도와 효과 초기화 | `Bumpit/Saved/Tests/weighted_shop.json` |

확인 기록:

- 분열공까지 적용한 상태에서 진행 테스트 **77개 검사 통과**.
- 무게 구슬·리롤 상점을 적용한 상태에서 상점 테스트 **34개 검사 통과**.
- 최종 상점 화면에서 상품 구매 후 리롤해도 구매한 칸이 빈칸으로 남는 표시 확인.
- 위 기록은 각 변경 단계의 결과이며, 패키징 빌드 검증을 의미하지 않는다. 이후 변경 시 해당 테스트를 재실행한다.
- `weighted_shop_playtest.py`는 `ball_progression_playtest.py`의 실행기를 재사용하므로 두 파일을 함께 유지한다.
- 기존 `blueprint_playtest.py`에는 이전 장애물 구매/무료 회수 규칙을 전제로 한 검사가 있다. 현재 진행 규칙의 기준 테스트로 사용하지 않는다.

`Saved`는 Git 제외 경로이므로 결과 JSON과 캡처는 로컬 생성물이다.

## 8. 마이그레이션 스크립트와 협업 시 주의점

`Bumpit/Tools/`의 스크립트는 적용 이력과 그래프 변경 내용을 확인하는 참고 자료다. 기반 상태부터 재구성할 때의 적용 순서는 다음과 같다.

1. `apply_ball_progression.py`
2. `apply_special_balls.py`
3. `apply_split_and_bumper_balls.py`
4. `finalize_ball_progression.py`
5. `apply_weighted_ball_shop.py`

공통 그래프 생성 유틸리티는 `blueprint_graph.py`다. 이 도구는 UE 5.8의 `EditorToolset` Blueprint 편집 API를 사용한다.

**현재 프로젝트에 위 스크립트를 일괄 재실행하지 않는다.** 일회성 마이그레이션이며 일부는 중복 적용을 차단한다. 기존 노드 이름을 기준으로 연결을 수정하는 코드가 있으므로 다른 작업자가 그래프를 편집한 이후에는 그대로 적용할 수 있다고 가정하지 않는다. 특히 `apply_special_balls.py`만 따로 실행하면 최종 요구사항 이전의 임시 특수공 동작을 적용할 수 있다.

협업 분담 예시:

- 상점·HUD: `BP_BumpitHUD` 담당자 한 명이 구매 입력과 화면을 함께 수정.
- 스테이지·밸런스: `BP_RoundRules` 담당자가 구슬 ID, 가격, 점수 및 리롤 규칙 관리.
- 물리·특수 효과: `BP_PinballTable` 담당자가 질량, 반사, 분열 및 종료 상태 관리.

`.uasset`은 텍스트처럼 자동 병합하기 어렵다. 같은 Blueprint를 동시에 수정하지 않도록 담당을 정하고, 필요한 공통 변경은 담당자에게 함수·변수 단위로 전달한다. 관련 Blueprint가 서로 참조하므로 기능 변경을 넘길 때 필요한 자산을 빠뜨리지 않는다.

외부 commandlet으로 자산을 수정할 때는 열린 에디터가 파일을 잠글 수 있다. 실제로 이번 작업 중 저장이 막힌 적이 있어 에디터를 저장·종료한 뒤 적용했다. 에디터에서 작업 중이라면 내부에서 수정하거나, 저장·종료 후 외부 변경을 적용한다.

현재 조작은 SPACE 충전/발사·결과 확인, 1 테이블, 2 상점, WASD 이동, R 둘러보기, 좌클릭 배치, 우클릭 철거권 사용이다. 기존 3D 맵, 육각 그리드, 카메라 이동과 범퍼 반사 흐름은 유지했다.

## 9. 기믹 범퍼·추가 구슬·테이블 확장 (2026-11-16, idibox)

기반: `main` / `b859c41`. 위 1~8절의 진행 규칙은 그대로 두고 **추가만** 했다. 구슬 ID 0~4의 의미는 바꾸지 않았다.

### 테이블 (`Tools/apply_table_tuning.py`)

- 발사 레인을 바깥 벽 쪽 22cm 통로로 좁히고, 45° 반사판(`Deflector`) 대신 반지름 72cm 둥근 모서리(`TopArc00`~`11`)를 넣었다.
- 레인이 줄어든 만큼 게임판이 577 → 623cm(약 1.08배)로 넓어졌다. 육각 칸, 골 9개, 장애물, 공(18 → 19.4cm)이 같은 비율로 커졌다. **분열공(`SplitBall`)도 같은 크기**이고, `MaybeSplit`의 레인 판정선도 새 칸막이(330)로 옮겼다.
- 발사 속도 760~1120(기존 780~1180), 레인 정지 재발사 `RailKick` 1000.
- 맵 `BumpitCell`에 에디터 전용 미리보기 테이블 `Pinball table preview`가 있다. 게임에서는 숨김·충돌 없음.

### 장애물: 무료 선택 카드 3장 → 7장 (`Tools/apply_gimmicks.py`)

| 카드 | 장애물 | 테이블 타입 | 효과 |
| --- | --- | --- | --- |
| 0~2 | 원형 범퍼, 왼쪽/오른쪽 반사판 | 1~3 | 기존 그대로 |
| 3 | 폭발 범퍼 | 4 | 튕긴 뒤 속도 × `BlastBoost`(1.8) |
| 4 | 자석 범퍼 | 5 | `MagnetRadius`(130cm) 안의 공을 끌어당김 (`MagnetPull`, 매 틱) |
| 5 | 황금 범퍼 | 6 | 맞을 때마다 범퍼 충돌 `GoldHits`(4)회 추가 |
| 6 | 워프 범퍼 | 7 | 판 위쪽(x 300, y ±220) 아무 데로 순간이동 |

- 라운드당 **무료 선택 1회** 규칙은 그대로다. 카드가 7장이라 한 번에 3장씩 보이고, 마우스 휠이나 클릭으로 넘긴다(`UpdateInventory`, `InvScroll`). `NextSelection`의 3장 휠은 `UpdateBoard`에서 뺐다.
- 기믹 범퍼는 원형 범퍼처럼 튕기고(`Bumper`, `RoundBumper` 태그), **분열공에도 똑같이 적용**된다(`ApplyGimmick`의 `Split` 인자, 황금은 `SplitHits`에 더함).
- 배치·철거권·스테이지 유지는 기존 장애물과 같다(`SetObstacle` → `SetGimmicks`).
- 카드 이름·색: HUD의 `ObstacleNames`, `ObstacleTints`. 머티리얼: `Materials/MI_Gimmick_*`.

### 구슬 ID 5, 6

| ID | 종류 | 가격 | 효과 |
| --- | --- | --- | --- |
| 5 | 고무공 | 4 | 벽 반발 95% (`BallWallHit`, `RubberBounce`) |
| 6 | 행운의 공 | 5 | 골 배율 2배 (`LaneMultiplier`에서 곱함, 정산 `ScoreBall`에 반영) |

- 상점 추첨은 0~6(`ResetShop`, `RerollOffers`), 구매 가능 ID도 0~6(`Purchase`).
- `BallName`, `BallCost`, `BallDescription`, `RefreshBall`에 5, 6 분기를 **추가**했다. 0~4 분기는 그대로다.
- 머티리얼: `MI_Ball_Rubber`, `MI_Ball_Lucky`.

### 테스트

- `Tests/gimmick_playtest.py`(새로 추가, 42개): 카드 7장, 배치·표시, 자석 목록, 철거, 폭발·황금·워프 효과, 5·6번 구슬 구매·발사·색·점수.
- 기존 테스트는 범위만 넓혔다: `ball_progression_playtest.py`의 잘못된 카드 번호 3 → 7, `weighted_shop_playtest.py`의 상품 ID 0~4 → 0~6.
- 2026-11-16 기준 `ball_progression` 77개, `weighted_shop` 34개, `gimmick` 42개 모두 통과(`-nullrhi`).
- 실제 플레이 감각(자석 세기, 폭발 반동, 고무공 반발, 7장 카드 화면 배치)은 화면 있는 에디터에서 확인이 필요하다.

### 스크립트

순서: `apply_table_tuning.py` → `apply_gimmicks.py`. 둘 다 여러 번 실행해도 결과가 같다(두 번째 실행에서 바뀌는 값 0개 확인). 함수를 통째로 다시 쓰는 것은 새로 만든 함수와 `DrawBumperSlots`, `RefreshBall`, 그리고 5·6번을 더한 `BallName`/`BallCost`/`BallDescription`/`LaneMultiplier`뿐이다. 이 함수들을 에디터에서 고쳤다면 스크립트를 다시 실행하기 전에 스크립트 쪽 코드에도 반영해야 한다.


## 10. 리롤 비용과 발사할 공 선택 (2026-11-16)

- 리롤 비용은 스테이지마다 5크레딧부터 시작하고, 성공할 때마다 5씩 오른다(5 → 10 → 15 → …). `BP_RoundRules.RerollCost`, `ResetShop`에서 초기화.
- `BP_BumpitHUD.RerollShop`은 잔액과 기존 구매 가능 조건을 먼저 확인한다. 실패 시 돈·비용·상품 모두 유지. 구매한 빈칸은 계속 비어 있다. 상점 버튼은 다음 비용을 표시한다.
- 테이블/상점에서 Q로 아직 발사하지 않은 구매 공을 순환한다. `CycleBall`이 `BallsUsed` 위치의 공을 큐 끝으로 옮기고 `RefreshBall`로 재질·질량·속도를 갱신한다. 이미 사용한 큐 앞부분과 총 라운드 수는 유지한다.
- 충전·발사·결과 표시·카메라 전환/둘러보기 중에는 교체하지 않는다. 남은 공이 1개면 그대로 유지한다. 테이블 발사 패널에 `Q 공 바꾸기 · 발사 전` 안내를 표시한다.
- 이전 문서의 ‘구매 순서대로 발사’는 기본 순서이며, 이제 Q로 남은 순서를 바꿀 수 있다. 이전 무료 리롤 설명은 이 절로 대체한다.
- 적용 스크립트: `Tools/apply_shop_controls.py`(1회용). 기존 `apply_weighted_ball_shop.py`를 다시 실행하면 최신 규칙을 덮어쓰므로 실행하지 않는다.
- `Tests/shop_controls_playtest.py`: 비용 차감/증가, 잔액 부족, 구매 빈칸 유지, 발사 중 차단, 남은 공 순환과 프리뷰, 스테이지 비용 초기화. 테스트 전용 초기화 함수는 메모리에만 만들며 자산에는 저장하지 않는다.
- `weighted_shop_playtest.py`의 무작위 상품 샘플링은 비용과 독립적으로 `RerollOffers`를 호출한다. 실제 UI 리롤 비용은 위 전용 테스트에서 확인한다.

## 11. 액션 발판과 무료 랜덤 선택 (2026-11-18)

대쉬·복사·회전 발판과 매 라운드 랜덤 3개 중 무료 1개 선택을 추가했다. 장애물은 상점에서 크레딧으로 구매하지 않는다. 상세 규칙과 구현 위치는 [ACTION_TILES_HANDOFF.md](ACTION_TILES_HANDOFF.md)를 참고한다.


## 2026-12-07 정산 중 스페이스로 넘기면 화면 흔들림 끄기

점수판 정산(BP_BumpitShow 탤리)이 진행 중일 때 스페이스로 다음 단계(NextStage)로 넘어가면, 남은 정산의 마일스톤 카메라 흔들림이 게임 화면에서 계속 나던 문제를 고쳤다.

- `BP_BumpitShow.TallyShake`: HUD의 `Phase >= 2`(결과/연출)일 때만 카메라를 흔든다. 플레이어 컨트롤러 → GetHUD → BP_BumpitHUD 캐스트 → Phase 비교 → 기존 분기로 이어진다. 정산 숫자와 소리 연출은 그대로다.
- `BP_BumpitHUD.NextStage`: `Phase = 0` 직후 `StopAllCameraShakes(Immediately=true)`로 이미 시작된 흔들림도 바로 끈다.
