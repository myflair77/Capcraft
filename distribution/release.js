function isAllowedDownloadUrl(raw){
    try{
        const u=new URL(raw);
        if(u.protocol!=='https:')return false;
        if(u.hostname==='capcraft-zeta.vercel.app' && u.pathname.startsWith('/downloads/'))return true;
        if(u.hostname==='github.com' && u.pathname.startsWith('/myflair77/Capcraft/releases/download/'))return true;
        return false;
    }catch{return false;}
}
fetch('release.json', {cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json();}).then(data=>{
    if(!data.ready || !isAllowedDownloadUrl(data.installer_url))return;
    const button=document.getElementById('download');button.href=data.installer_url;button.textContent='Windows용 다운로드 ↓';
    const zipBtn=document.getElementById('download-zip');
    if(zipBtn && data.installer_zip_url && isAllowedDownloadUrl(data.installer_zip_url)){
        zipBtn.href=data.installer_zip_url;zipBtn.hidden=false;
    }
    document.getElementById('release-meta').textContent=`Capcraft ${data.display_version || data.version} · Windows 64비트 · ${data.size}`;
    if(/^[a-f0-9]{64}$/i.test(data.sha256)){document.getElementById('checksum').hidden=false;document.getElementById('hash').textContent=data.sha256;}
}).catch(()=>{});
