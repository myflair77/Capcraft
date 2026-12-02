# Capcraft 1.3.1

Windows 64비트용 초경량화 업데이트 배포입니다. 내부 버전 번호와 릴리즈 태그는 `1.3.1`입니다.

## 다운로드

- 다운로드 안내 페이지 (회사망 직접 다운로드 지원): https://capcraft-zeta.vercel.app/
- 일반 사용자는 **Capcraft_Setup_v1.3.1.exe**를 다운로드해 설치하세요. (기존 버전을 삭제하지 않고 그대로 덮어쓰기 업그레이드 가능)
- `.exe` 다운로드가 차단되는 환경에서는 **Capcraft_Setup_v1.3.1.zip**을 받아 압축을 푼 뒤 실행하세요.
- `SHA256SUMS.txt`에서 첨부파일의 SHA-256을 확인할 수 있습니다.

## v1.3.1 주요 변경 사항

- **미니 실행창 모니터 DPI 자동 스케일링**: 100% 일반 모니터와 175% 고해상도 노트북 등 모니터 배율·해상도에 맞춰 미니 실행창 아이콘과 전체 비율이 자동 조절됩니다.
- **편집창 옵션창 고정 & 상단 스크롤 여유**: 상단 옵션창을 열거나 닫거나 호버해도 캡처 이미지가 위아래로 출렁이지 않으며, 옵션창이 열려 있어도 마우스 휠로 이미지 최상단까지 옵션창 아래로 온전히 스크롤해 편집할 수 있습니다.
- **Vercel 직접 다운로드 호스팅**: GitHub Assets가 차단된 사내망에서도 `capcraft-zeta.vercel.app`에서 바로 설치파일과 원클릭 업데이트를 받을 수 있습니다.

## 참고

서명되지 않은 배포본이므로 Windows에서 게시자 경고를 표시할 수 있습니다. 보안 기능을 끄지 말고 공식 배포 출처와 해시를 확인하세요.

기존 사용자 설정(`.capcraft_settings.json`)과 캡처 기록(`.capcraft_history.json`)은 설치 폴더와 별도로 보관되어 업그레이드 후에도 그대로 유지됩니다.

전체 변경 이력은 [CHANGELOG.md](https://github.com/myflair77/Capcraft/blob/master/CHANGELOG.md)에서 확인할 수 있습니다.

## Code signing policy

현재 v1.3.1 파일은 미서명 상태입니다. SignPath Foundation 오픈소스 서명 지원 신청을 준비 중이며, 승인·인증서 발급·실제 서명은 완료되지 않았습니다.

- [Code signing policy](https://capcraft-zeta.vercel.app/signing.html)
- [개인정보 처리 안내](https://capcraft-zeta.vercel.app/privacy.html)
