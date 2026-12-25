# Render 무료 배포 — 화영 님용 단계별 안내

이 저장소(`hhinam30-bot/hostprice-radar`)를 무료 웹 서비스로 올리는 가장 쉬운 방법입니다.

## 방법 A · Blueprint (클릭 2~3번)

1. https://dashboard.render.com/login 에 접속해 **GitHub** 버튼으로 로그인합니다.
   (이미 글로벌 자금 흐름 앱을 올릴 때 Render 계정을 만드셨어요.)
2. 오른쪽 위 **New +** → **Blueprint** 를 누릅니다.
3. 저장소 목록에서 **`hhinam30-bot/hostprice-radar`** 를 고르고 **Connect**.
4. 저장소 안의 `render.yaml` 설정이 자동으로 채워집니다. **Apply** 버튼을 누릅니다.
5. 1~2분 뒤 초록색 **Live** 가 뜨면 완료! 주소는 `https://hostprice-radar.onrender.com` 입니다.

## 방법 B · Web Service (직접 만들기)

1. https://dashboard.render.com/web/new 를 엽니다.
2. 저장소 **`hhinam30-bot/hostprice-radar`** 를 고르고 **Connect**.
3. 아래처럼 채웁니다.
   - **Name**: `hostprice-radar`
   - **Runtime**: Python
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app --workers 1 --threads 8 --timeout 60`
   - **Instance Type**: **Free**
4. **Create Web Service** → 1~2분 뒤 **Live**.

## 신청자(얼리 액세스) 목록 확인 방법

무료 플랜은 서버를 다시 배포하면 파일이 초기화돼요. 배포를 다시 하기 전에는 꼭 아래로 내려받아 두세요.

1. Render 대시보드 → `hostprice-radar` → **Environment** → **Add Environment Variable**
   - Key: `HOSTPRICE_ADMIN_KEY`
   - Value: 원하는 비밀 문자열 (예: 길고 어려운 문자·숫자 조합)
2. 주소 뒤에 아래를 붙여 브라우저로 열면 신청자 이메일·도시·신청 시각이 JSON으로 보입니다.
   `https://hostprice-radar.onrender.com/api/admin/waitlist?key=위에서정한키`
3. 신청자 수만 보고 싶을 때: `https://hostprice-radar.onrender.com/api/waitlist/count`
   (이메일은 나오지 않고 도시별 건수만 나옵니다.)

## 알아두실 점

- 무료 플랜은 15분 동안 아무도 접속하지 않으면 잠들어요. 오랜만에 열면 첫 화면까지 30~50초 걸릴 수 있습니다.
- 한국어로 보려면 화면 오른쪽 위 **EN | 한국어** 중 **한국어**를 누르세요. 해외 방문자에게는 **EN**이 기본으로 보입니다.
- 이 주소를 친구나 지인에게 보내 "무료 체험 신청"을 눌러 보게 하면 실제 수요 테스트가 됩니다.
