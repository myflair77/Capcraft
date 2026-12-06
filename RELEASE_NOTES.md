# Capcraft 1.3.2

Windows 64비트용 업데이트 배포입니다. 내부 버전 번호와 릴리즈 태그는 `1.3.2`입니다.

## 다운로드

- 다운로드 안내 페이지 (회사망 직접 다운로드 지원): https://capcraft-zeta.vercel.app/
- 일반 사용자는 **Capcraft_Setup_v1.3.2.exe**를 다운로드해 설치하세요. (기존 버전을 삭제하지 않고 그대로 덮어쓰기 업그레이드 가능)
- `.exe` 다운로드가 차단되는 환경에서는 **Capcraft_Setup_v1.3.2.zip**을 받아 압축을 푼 뒤 실행하세요.
- `SHA256SUMS.txt`에서 첨부파일의 SHA-256을 확인할 수 있습니다.

## v1.3.2 주요 변경 사항

- **실행파일 이름 `Capcraft.exe` 영구 고정**: 업데이트할 때마다 실행파일명이 바뀌어 작업표시줄·바탕화면 단축아이콘이 끊어지던 문제를 근본적으로 해결했습니다. 앞으로 어떤 버전으로 업데이트해도 기존 단축아이콘을 그대로 사용할 수 있습니다.
- **기존 단축아이콘 자동 연결 마이그레이션**: 설치 시 바탕화면·시작 메뉴·작업표시줄 고정 폴더의 기존 `Capcraft` 바로가기들을 자동으로 새 `Capcraft.exe`로 연결해 줍니다.

## 참고

서명되지 않은 배포본이므로 Windows에서 게시자 경고를 표시할 수 있습니다. 보안 기능을 끄지 말고 공식 배포 출처와 해시를 확인하세요.

기존 사용자 설정(`.capcraft_settings.json`)과 캡처 기록(`.capcraft_history.json`)은 설치 폴더와 별도로 보관되어 업그레이드 후에도 그대로 유지됩니다.

전체 변경 이력은 [CHANGELOG.md](https://github.com/myflair77/Capcraft/blob/master/CHANGELOG.md)에서 확인할 수 있습니다.

## Code signing policy

현재 v1.3.2 파일은 미서명 상태입니다. SignPath Foundation 오픈소스 서명 지원 신청을 준비 중이며, 승인·인증서 발급·실제 서명은 완료되지 않았습니다.

- [Code signing policy](https://capcraft-zeta.vercel.app/signing.html)
- [개인정보 처리 안내](https://capcraft-zeta.vercel.app/privacy.html)
