import { ml_dsa65 as dsa } from '@noble/post-quantum/ml-dsa.js';
import { bytesToHex as hex, hexToBytes as bytes } from '@noble/hashes/utils.js';
import { sha256 } from '@noble/hashes/sha2.js';

const utf8 = s => new TextEncoder().encode(s);
const canonical = fields => utf8(JSON.stringify(['VALINS','1',fields[0],'lab',...fields.slice(1)]));
const address = pk => 'v' + hex(sha256(pk));
const random = n => crypto.getRandomValues(new Uint8Array(n));
const magic = utf8('VALINS-LAB-BROWSER-1');
const seal = async (password, salt) => {
  const key = await crypto.subtle.importKey('raw',utf8(password),'PBKDF2',false,['deriveKey']);
  return crypto.subtle.deriveKey({name:'PBKDF2',hash:'SHA-256',iterations:600000,salt},
    key,{name:'AES-GCM',length:256},false,['encrypt','decrypt']);
};
let keys;
function lock() {
  keys?.secretKey.fill(0);
  keys = null;
}
async function open(password, file) {
  if (password.length < 12) throw Error('Use pelo menos 12 caracteres.');
  let salt, iv, seed, backup;
  if (file) {
    if (file.size !== magic.length+16+12+32+16) throw Error('Selecione uma carteira do navegador.');
    const raw = new Uint8Array(await file.arrayBuffer());
    if (hex(raw.slice(0,magic.length))!==hex(magic)) throw Error('Arquivo incompatível.');
    const body = raw.slice(magic.length);
    salt = body.slice(0,16);
    iv = body.slice(16,28);
    try {
      seed = new Uint8Array(await crypto.subtle.decrypt({name:'AES-GCM',iv,additionalData:magic},await seal(password,salt),body.slice(28)));
    } catch { throw Error('Senha incorreta ou arquivo danificado.'); }
  } else {
    seed = random(32);
    salt = random(16);
    iv = random(12);
    const encrypted = await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:magic},await seal(password,salt),seed);
    backup = new Blob([magic,salt,iv,encrypted],{type:'application/octet-stream'});
  }
  lock();
  keys = dsa.keygen(seed);
  seed.fill(0);
  return {address:address(keys.publicKey),backup};
}
function receive(node) {
  const pk = keys.publicKey;
  const signature = dsa.sign(canonical(['RECEIVE',hex(pk),node]),keys.secretKey);
  return 'valins1:' + btoa(String.fromCharCode(...pk,...bytes(node),...signature)).replaceAll('+','-').replaceAll('/','_');
}
function destination(raw,state) {
  if(raw.startsWith('valins1:')) {
    if(raw.length>10000) throw Error('Código inválido.');
    const data = Uint8Array.from(atob(raw.slice(8).replaceAll('-','+').replaceAll('_','/')), c => c.charCodeAt(0));
    const n = dsa.lengths.publicKey;
    const pk = data.slice(0,n), node = hex(data.slice(n,2*n));
    if(!dsa.verify(data.slice(2*n),canonical(['RECEIVE',hex(pk),node]),pk)) throw Error('Assinatura do destinatário inválida.');
    const existing = Object.entries(state.accounts).find(([,a])=>a.address===address(pk));
    if(existing) return {...existing[1],target:existing[0]};
    if(!Object.values(state.nodes).includes(node)) throw Error('Representante de outra rede.');
    return {address:address(pk),target:raw,create:['CREATE','',hex(pk),node]};
  }
  const entry = Object.entries(state.accounts).find(([name,a])=>[name,a.address,a.code].includes(raw));
  if(!entry) throw Error('Conta ausente ou código desatualizado.');
  return {...entry[1],target:entry[0]};
}
function owns(account) { return !!keys && account.address===address(keys.publicKey); }
function authorize(data,account,amount,state) {
  if(!owns(account)) throw Error('Abra a carteira correta.');
  const at = String(Date.now());
  const op = data.action==='change' ? ['CHANGE_REPRESENTATIVE',account.instance,state.nodes[data.target]] :
    data.action==='register' ? ['REGISTER_NAME',account.instance,data.target,'100'] :
    (() => {
      const dest = destination(data.target,state);
      return ['TRANSFER',account.instance,dest.create || ['CREDIT',dest.instance],amount];
    })();
  const until=String(state.slot+2);
  const payload = canonical([...op,String(BigInt(account.nonce)+1n),at,until]);
  return {...data,at,until,signature:hex(dsa.sign(payload,keys.secretKey))};
}
window.personal = {open,lock,receive,destination,authorize,owns};
