# Capcraft 1.3.0

Windows 64비트용 **초경량화 메이저 업데이트** 배포입니다. 내부 버전 번호와 릴리즈 태그는 `1.3.0`입니다.

## 다운로드

- 일반 사용자는 **Capcraft_Setup_v1.3.0.exe**를 다운로드해 설치하세요. (기존 버전을 삭제하지 않고 그대로 덮어쓰기 업그레이드 가능, 구 버전 바로가기·실행파일 자동 정리)
- 회사 보안망 등에서 `.exe` 직접 다운로드가 차단되는 경우 **Capcraft_Setup_v1.3.0.zip**을 받아 압축을 푼 뒤 실행하세요.
- 기존 **v1.2.2 / v1.2.3 / v1.2.4** 사용자는 앱 내 업데이트 알림 또는 `지금 업데이트` 버튼 클릭만으로 자동 업그레이드할 수 있습니다.
- 안내 페이지: https://capcraft-zeta.vercel.app/
- `SHA256SUMS.txt`에서 첨부파일의 SHA-256을 확인할 수 있습니다.

## v1.3.0 주요 변경 사항

- **Windows 기본 Edge WebView2 전환**: 430 MB 내장 크로미움(`PyQt6-WebEngine`)을 제거하고 Windows 기본 Edge WebView2로 전환해 설치 용량과 실행 속도를 대폭 개선했습니다.
- **로컬 오프라인 OCR 모델팩 최초 1회 자동 다운로드 분리**: 기본 설치 용량을 획기적으로 줄이면서, 처음 OCR 기능을 사용할 때만 모델팩(`Capcraft_OCR_Pack_v1.zip`)을 1회 자동 다운로드·검증 후 로컬에 보관합니다. 이후에는 완전 오프라인으로 동작하며 앱 업데이트 시 다시 받지 않습니다.
- **불필요 번들 정리**: 290 MB `lingua` 바이너리를 경량 5개 언어 판별기로 대체하고 미사용 OpenCV 동영상 코덱·Qt 다국어 번역 파일을 제거했습니다.

## 참고

서명되지 않은 배포본이므로 Windows에서 게시자 경고를 표시할 수 있습니다. 보안 기능을 끄지 말고 공식 배포 출처와 해시를 확인하세요.

기존 사용자 설정(`.capcraft_settings.json`)과 캡처 기록(`.capcraft_history.json`)은 설치 폴더와 별도로 보관되어 업그레이드 후에도 그대로 유지됩니다.

전체 변경 이력은 [CHANGELOG.md](https://github.com/myflair77/Capcraft/blob/master/CHANGELOG.md)에서 확인할 수 있습니다.

## Code signing policy

현재 v1.3.0 파일은 미서명 상태입니다. SignPath Foundation 오픈소스 서명 지원 신청을 준비 중이며, 승인·인증서 발급·실제 서명은 완료되지 않았습니다.

- [Code signing policy](https://capcraft-zeta.vercel.app/signing.html)
- [개인정보 처리 안내](https://capcraft-zeta.vercel.app/privacy.html)
