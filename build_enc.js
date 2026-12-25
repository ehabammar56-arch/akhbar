const fs=require('fs'), crypto=require('crypto'), zlib=require('zlib');
const cfg=JSON.parse(fs.readFileSync('config.json','utf8'));
// الباندل الأول: اللي أول شاشة محتاجاه فعلاً
const NAMES=['news.json','highlights.json','digest.json','numbers.json','egfixtures.json',
 'weather.json','world.json','fixtures.json','horoscope.json','company.json',
 'stocks_list.json','fundamentals.json','breaking.json','sources.json'];
// الباندل التاني: بيتحمّل عند الطلب (تاب الأرشيف / البحث / تاب المعلومات)
const NAMES2=['archive.json'];
// باندل تالت: معلومات عامة (بيتجاب بعد أول رسم، عشان معلومة اليوم وشارة التاب)
const NAMES3=['info.json'];
// مفيش داعي نشحنهم خلاص: التطبيق مش بيقرأهم (curated مدموج في news، وextra_batch مش مستخدم)
const SKIP=['curated.json','extra_batch.json'];

function load(names){
  const data={};
  for (const n of names) if (fs.existsSync(n)) { try { data[n]=JSON.parse(fs.readFileSync(n,'utf8')); } catch(e){ console.error('skip',n,e.message); } }
  return data;
}
// نفس الـsalt بين كل بناء وبناء: عشان المفتاح المحفوظ على جهاز المستخدم يفضل صالح للباندلين
function prevSalt(){
  try { const prev=JSON.parse(fs.readFileSync('data.enc.json','utf8')); if (prev.salt) return Buffer.from(prev.salt,'hex'); } catch(e){}
  return null;
}
const salt = prevSalt() || crypto.randomBytes(16);

function enc(data, out){
  let body;
  if ((cfg.mode||'private')==='public') {
    body={v:1,mode:'public',data:data};
    fs.writeFileSync(out, JSON.stringify(body));
    console.log(out, 'public', Math.round(fs.statSync(out).size/1024)+'KB', Object.keys(data).length+' files');
    return;
  }
  const iv=crypto.randomBytes(12);
  const key=crypto.pbkdf2Sync(cfg.password, salt, cfg.iterations|0, 32, 'sha256');
  const c=crypto.createCipheriv('aes-256-gcm', key, iv);
  const plain=Buffer.from(JSON.stringify(data),'utf8');
  const packed=zlib.gzipSync(plain,{level:9});
  const ct=Buffer.concat([c.update(packed), c.final()]);
  body={v:1,mode:'private',z:'gzip',it:cfg.iterations|0,salt:salt.toString('hex'),iv:iv.toString('hex'),tag:c.getAuthTag().toString('hex'),ct:ct.toString('base64')};
  console.log('payload '+Math.round(plain.length/1024)+'KB -> gzip '+Math.round(packed.length/1024)+'KB');
  fs.writeFileSync(out, JSON.stringify(body));
  console.log(out, body.mode, Math.round(fs.statSync(out).size/1024)+'KB', Object.keys(data).length+' files');
}

const a=load(NAMES);
enc(a,'data.enc.json');
const b=load(NAMES2);
enc(b,'data2.enc.json');
const c=load(NAMES3);
enc(c,'data3.enc.json');
