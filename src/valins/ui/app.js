'use strict';
const $ = id => document.getElementById(id);
const fmt = cents => {
  const n = BigInt(cents);
  return (n / 100n).toLocaleString('pt-BR') + ',' + String(n % 100n).padStart(2, '0');
};
const message = (id, text) => {
  $(id).textContent = text || '';
  $(id).hidden = !text;
};
let state, online = false, review, sending = false, current;
const receipts = new Map();
function remember(address,receipt) {
  receipts.set(address,receipt);
  try {
    if(receipt) localStorage.setItem('valins:pending:'+address,JSON.stringify(receipt));
    else localStorage.removeItem('valins:pending:'+address);
  } catch { /* In-memory protection remains active if storage is unavailable. */ }
}
function lastRequest(account) {
  const address=account.address;
  try {
    const stored=localStorage.getItem('valins:pending:'+address);
    if(stored) receipts.set(address,JSON.parse(stored));
  } catch { /* Storage may be unavailable. */ }
  const request=receipts.get(address);
  return request?.from===account.instance ? request : null;
}
const account = () => state?.accounts[$('account').value];

function history() {
  const user = account();
  if (!user) return;
  const rows = [];
  for (const e of state.events) {
    if (user.instance !== e.source && user.instance !== e.destination) continue;
    const incoming = e.destination === user.instance;
    const kind = e.change ? 'change' : incoming ? 'in' : 'out';
    if ($('filter').value !== 'all' && $('filter').value !== kind) continue;
    const row = document.createElement('div');
    row.className = 'entry ' + kind;
    row.innerHTML = '<span class="icon" aria-hidden="true"></span><div><strong></strong><small></small></div><b></b>';
    row.querySelector('span').textContent = e.change ? '⇄' : incoming ? '↙' : '↗';
    row.querySelector('strong').textContent = e.change ? 'Troca de representante' :
      e.registration ? 'Registro de ' + e.registration : incoming ? 'Recebido de ' + e.sender : 'Enviado para ' + e.receiver;
    const link = document.createElement('button');
    link.className = 'blockLink';
    link.textContent = 'Bloco ' + e.height + ' · Confirmado ↗';
    link.onclick = () => window.inspectHeight(e.height);
    row.querySelector('small').append(link);
    if (!e.change) row.querySelector('b').textContent = (incoming ? '+ ' : '− ') + fmt(e.amount);
    rows.push(row);
  }
  $('events').replaceChildren(...rows);
  if (!rows.length) $('events').textContent = 'Nenhuma movimentação neste filtro.';
}

function render() {
  const a = account();
  current = $('account').value;
  $('balance').textContent = fmt(a.balance);
  $('unit').textContent = a.balance === '100' ? 'valim' : 'valins';
  $('height').textContent = '#' + state.height;
  $('quorum').textContent = fmt(state.quorum) + ' valins';
  $('node').textContent = a.node;
  $('wallet').textContent = a.wallet;
  $('phase').textContent = online ? state.phase : 'Sem conexão';
  $('neighbors').textContent = online ? 'Conexões WSS de ' + state.observer.toUpperCase() + ' · ' +
    (state.peers.map(name => name.toUpperCase()).join(', ') || 'aguardando vizinhos') : '';
  const stalled = state.warning ? state.warning + ' Faltam ' + fmt(state.missing) + ' valins de apoio.' : '';
  message('warning', online ? [stalled,a.alert].filter(Boolean).join(' ') : 'Sem conexão com os nós. Os dados exibidos podem estar desatualizados.');
  const submitted=lastRequest(a);
  const found=submitted && state.events.find(e => e.id===submitted.id && e.source===a.instance);
  const waiting=state.queued.find(e=>e.source===a.instance);
  const pending=submitted && !found && state.height<submitted.until;
  const blocked=!online || sending || !!state.warning || !!waiting || !!pending || !state.height;
  $('pay').disabled = blocked || a.balance==='0';
  $('confirm').disabled = blocked;
  $('receive').disabled = !online;
  $('register').hidden = current.startsWith('@');
  $('changeBank').hidden = !personal.owns(a);
  $('changeBank').disabled = blocked;
  $('register').disabled = blocked || BigInt(a.balance)<100n;
  message('expiry',a.expires ? 'Saldo zero. Receba até o bloco ' + a.expires + ' para manter a conta.' : '');
  let notice='';
  if(waiting?.included) notice='Em votação no bloco #'+waiting.height+'. Aguarde a confirmação.';
  else if(waiting && state.slot < (waiting.valid_until || waiting.height)) {
    notice='Aguardando inclusão até o bloco #'+(waiting.valid_until || waiting.height)+'.';
  } else if(waiting || pending) {
    notice=state.slot < submitted?.until ? 'Aguardando inclusão até o bloco #'+submitted.until+'.' :
      'Aguardando o checkpoint #'+(submitted?.until || waiting.valid_until)+'. Não repita a operação.';
  } else if(found) notice='Operação confirmada no bloco #'+found.height+'.';
  else if(submitted) notice=submitted.id ? 'Operação expirada. Confira o extrato antes de tentar novamente.' : 'Resposta indisponível. Confira o extrato antes de repetir.';
  message('notice',notice);
  history();
  window.dispatchEvent(new Event("chainupdate"));
}

async function refresh() {
  try {
    const res = await fetch('/api', {signal: AbortSignal.timeout(8000)});
    if (!res.ok) throw Error();
    const next = await res.json();
    const names = Object.keys(next.accounts).sort();
    if (!state || names.join() !== Object.keys(state.accounts).sort().join()) {
      const previous = account()?.instance;
      const same = names.find(n => next.accounts[n].instance === previous);
      $('account').replaceChildren(...names.map(name => new Option(label(name),name)));
      $('account').value = same || (names.includes('@joao') ? '@joao' : names[0]);
    }
    if (state && accountChanged(next)) $('dialog').close();
    state = next;
    online = true;
    $('account').disabled = false;
    render();
  } catch {
    online = false;
    if (state) render();
    else message('warning','Sem conexão com a rede local. Tentando novamente…');
  }
  const b = state?.block;
  const votingSoon = online && b && b.elapsed >= b.maturity - 1300 && b.elapsed <= b.tally;
  setTimeout(refresh, votingSoon ? 250 : online ? 1000 : 2500);
}
function accountChanged(next) {
  return state.accounts[current]?.id !== next.accounts[current]?.id;
}
function panel(id, title) {
  for (const name of ['form','review','share','naming']) $(name).hidden = name !== id;
  $('title').textContent = title;
  message('error','');
  if (!$('dialog').open) $('dialog').showModal();
}
$('account').onchange = () => { $('filter').value = 'all'; render(); };
$('filter').onchange = history;
$('close').onclick = () => $('dialog').close();
$('pay').onclick = () => {
  $('form').reset();
  $('contacts').replaceChildren(...Object.keys(state.accounts).filter(n => n !== current).map(n => new Option(label(n),n)));
  panel('form','Pagar com ' + label(current));
  $('target').focus();
};
$('back').onclick = () => review.action==='change' ? $('dialog').close() : review.action ? panel('naming','Comprar nome') : panel('form','Pagar com ' + label(current));
$('form').onsubmit = e => {
  e.preventDefault();
  const raw = $('target').value.trim();
  let dest;
  try { dest = personal.destination(raw,state); }
  catch { return message('error','Confira o código completo, nome ou endereço do destinatário.'); }
  const target = dest.target;
  if (dest.address===account().address) return message('error','Escolha outra conta.');
  let previous;
  try { if(target.startsWith('@')) previous=localStorage.getItem('valins:contact:'+target); }
  catch { /* The address remains visible if storage is disabled. */ }
  const changed = previous && previous !== dest.address;
  const value = $('value').value.trim();
  if (!/^[0-9]{1,17}([,.][0-9]{1,2})?$/.test(value)) return message('error','Informe um valor como 12,50.');
  const [whole, fraction=''] = value.split(/[,.]/);
  const amount = BigInt(whole)*100n + BigInt(fraction.padEnd(2,'0'));
  if (!amount || amount > BigInt(account().balance)) return message('error','Valor zero ou saldo insuficiente.');
  review = {source:current,target,value,ledger:state.ledger};
  $('summary').textContent = fmt(amount) + (amount === 100n ? ' valim' : ' valins') + ' para ' + (dest.create ? 'nova conta' : label(target));
  $('detail').textContent = (changed ? 'ATENÇÃO! O titular desse nome mudou. Confira antes de pagar. ' : '') + 'Confira o endereço de destino ' + dest.address;
  $('detail').classList.toggle('changed',!!changed);
  $('closing').hidden = String(amount) !== account().balance;
  $('confirm').textContent = account().demo || personal.owns(account()) ? 'Confirmar pagamento' : 'Preparar assinatura';
  panel('review','Confira os dados');
};
$('confirm').onclick = async () => {
  if (sending) return;
  if (review.ledger !== state.ledger) return message('error','Os saldos ou as contas mudaram. Revise novamente.');
  const from = account().instance, address=account().address, until=state.slot+2;
  const [whole, fraction=''] = (review.value || "1").split(/[,.]/);
  const amount = String(BigInt(whole)*100n + BigInt(fraction.padEnd(2,'0')));
  const request = personal.owns(account()) ? personal.authorize(review,account(),amount,state) : review;
  const contact = !review.action && state.accounts[review.target];
  sending = true;
  $('confirm').disabled = $('back').disabled = true;
  try {
    const res = await fetch('/pay',{method:'POST',headers:{'Content-Type':'application/json','X-Valins':state.token},body:JSON.stringify(request)});
    const result = await res.json();
    if (!res.ok) return message('error',result.error);
    if (result.command) {
      share('Assine no terminal','Na pasta do projeto, execute o comando abaixo. Confira o destino e o valor antes de digitar a senha no terminal.',result.command);
    } else {
      try { if (contact && review.target.startsWith('@')) localStorage.setItem('valins:contact:'+review.target,contact.address); }
      catch { /* A storage error cannot undo submission. */ }
      remember(address,{id:result.id,until:result.valid_until || result.height,from});
      state.pending = [result.height];
      $('dialog').close();
    }
  } catch {
    remember(address,{from,until});
    message('error','Resposta indisponível. Confira o extrato antes de repetir.');
  } finally {
    sending = false;
    $('back').disabled = false;
    render();
  }
};
function share(title,instruction,code,qr=false,copyLabel='Copiar comando') {
  $('instruction').textContent = instruction;
  $('code').value = code;
  $('qr').hidden = !qr;
  if (qr) $('qr').src = '/qr?name=' + encodeURIComponent(current) + '&code=' + encodeURIComponent(code);
  $('copy').textContent = qr ? 'Copiar código' : copyLabel;
  panel('share', title);
}
$('receive').onclick = () => share('Receber em ' + label(current),'Compartilhe o QR Code ou cole o código no campo de destinatário da carteira Valins.',account().code,true);
$('copy').onclick = async () => {
  try { await navigator.clipboard.writeText($('code').value); $('copy').textContent = 'Copiado'; }
  catch { $('code').select(); message('error','Selecione e copie o texto acima.'); }
};
function label(name) { return name.startsWith('@') ? name : name.slice(0,9)+'…'+name.slice(-6); }
$('changeBank').onclick=()=>{
  const target=$('bank').value;
  if(target===account().node) return message('walletError','Escolha outro representante.');
  message('walletError','');
  review={source:current,target,action:'change',ledger:state.ledger};
  $('summary').textContent='Mudar o representante de '+label(current)+' para '+target;
  $('detail').classList.remove('changed');
  $('detail').textContent='O novo representante votará com o peso do seu saldo após a confirmação.';
  $('closing').hidden=true;
  $('confirm').textContent='Confirmar troca';
  panel('review','Trocar representante');
};
$('register').onclick = () => panel('naming','Comprar nome');
$('naming').onsubmit = e => {
  e.preventDefault();
  const target = $('alias').value.trim();
  if(!/^@[a-z][a-z0-9]{3,11}$/.test(target) || state.accounts[target]) return message('error','Nome inválido ou ocupado.');
  review={source:current,target,action:'register',ledger:state.ledger};
  $('summary').textContent='Registrar '+target+' por 1 valim';
  $('detail').classList.remove('changed');
  $('detail').textContent='O registro é único. Ao confirmar o bloco, 1 valim sai de circulação. Se o registro falhar, o saldo não muda.';
  $('closing').hidden=account().balance!=='100';
  $('confirm').textContent=personal.owns(account()) ? 'Comprar e queimar 1 valim' : 'Preparar assinatura';
  panel('review','Confira seu nome');
};
$('backupFile').onchange = () => {
  const restore=!!$('backupFile').files.length;
  $('repeatLabel').hidden=restore;
  $('openWallet').textContent=restore ? 'Abrir carteira' : 'Criar e baixar carteira';
};
$('unlock').onsubmit = async e => {
  e.preventDefault();
  const password=$('password').value,file=$('backupFile').files[0];
  if (!file && password!==$('repeat').value) return message('walletError','As senhas são diferentes.');
  if (!state || !online) return message('walletError','Aguarde a conexão com o laboratório.');
  $('openWallet').disabled=true;
  try {
    const {address,backup}=await personal.open(password,file);
    if(backup){
      const link=document.createElement('a');
      link.href=URL.createObjectURL(backup);
      link.download='carteira-'+address.slice(1,13)+'.valins';
      link.click();
      setTimeout(()=>URL.revokeObjectURL(link.href),30000);
    }
    $('address').textContent='Endereço · '+address;
    $('bank').replaceChildren(...Object.keys(state.nodes).map(n=>new Option(n,n)));
    $('opened').hidden=false;
    $('unlock').hidden=true;
    const found=Object.keys(state.accounts).find(n=>personal.owns(state.accounts[n]));
    if(found) { $('account').value=found; $('bank').value=state.accounts[found].node; render(); }
    message('walletError','');
  } catch(err){message('walletError',err.message);}
  finally { $('password').value=$('repeat').value=''; $('openWallet').disabled=false; }
};
$('lockWallet').onclick=()=>{
  personal.lock();
  $('opened').hidden=true;
  $('unlock').hidden=false;
  $('address').textContent='';
  $('unlock').reset();
  $('backupFile').onchange();
};
$('firstCode').onclick=()=>share('Primeiro recebimento','Copie o código completo. Ele inclui sua chave pública e a escolha assinada do representante.',personal.receive(state.nodes[$('bank').value]),false,'Copiar código');
refresh();
