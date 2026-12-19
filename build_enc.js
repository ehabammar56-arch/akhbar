const fs=require('fs'), crypto=require('crypto');
const cfg=JSON.parse(fs.readFileSync('config.json','utf8'));
const NAMES=['news.json','archive.json','highlights.json','digest.json','curated.json','numbers.json',
 'weather.json','world.json','fixtures.json','info.json','horoscope.json','company.json',
 'stocks_list.json','fundamentals.json','breaking.json','extra_batch.json','sources.json'];
const data={};
for (const n of NAMES) if (fs.existsSync(n)) { try { data[n]=JSON.parse(fs.readFileSync(n,'utf8')); } catch(e){ console.error('skip',n,e.message); } }
let out;
if ((cfg.mode||'private')==='public') {
  out={v:1,mode:'public',data:data};
} else {
  // نفس الـsalt بين كل بناء وبناء: عشان المفتاح المحفوظ على جهاز المستخدم يفضل صالح
  let salt;
  try { const prev=JSON.parse(fs.readFileSync('data.enc.json','utf8')); if (prev.salt) salt=Buffer.from(prev.salt,'hex'); } catch(e){}
  if (!salt) salt=crypto.randomBytes(16);
  const iv=crypto.randomBytes(12);
  const key=crypto.pbkdf2Sync(cfg.password, salt, cfg.iterations|0, 32, 'sha256');
  const c=crypto.createCipheriv('aes-256-gcm', key, iv);
  const ct=Buffer.concat([c.update(Buffer.from(JSON.stringify(data),'utf8')), c.final()]);
  out={v:1,mode:'private',it:cfg.iterations|0,salt:salt.toString('hex'),iv:iv.toString('hex'),tag:c.getAuthTag().toString('hex'),ct:ct.toString('base64')};
}
fs.writeFileSync('data.enc.json', JSON.stringify(out));
console.log('data.enc.json', out.mode, Math.round(fs.statSync('data.enc.json').size/1024)+'KB', Object.keys(data).length+' files');
