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
let state, online = false, review, sending = false, submitted, current;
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
      incoming ? 'Recebido de ' + e.sender : 'Enviado para ' + e.receiver;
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
  $('pay').disabled = $('confirm').disabled = !online || sending || !!state.warning || state.queued.some(e => e.source === a.instance) || !state.height;
  $('receive').disabled = !online;
  const found = submitted && state.events.find(e => e.id === submitted.id);
  const waiting = state.queued.find(e => e.source === a.instance);
  if (found && found.source === a.instance && !waiting) {
    message('notice', 'Pagamento confirmado no bloco ' + found.height + '.');
  } else if (waiting) {
    message('notice', 'Pagamento pendente. Bloco previsto #' + waiting.height + '. A altura pode mudar.');
  } else if (submitted?.from === a.instance) {
    message('notice', 'Pedido enviado. Aguarde a propagação e confira o extrato antes de repetir.');
    $('pay').disabled = true;
  } else {
    message('notice', '');
  }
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
      $('account').replaceChildren(...names.map(name => new Option(name,name)));
      $('account').value = names.includes(current) ? current : names.includes('@joao') ? '@joao' : names[0];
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
  for (const name of ['form','review','share']) $(name).hidden = name !== id;
  $('title').textContent = title;
  message('error','');
  if (!$('dialog').open) $('dialog').showModal();
}
$('account').onchange = () => { $('filter').value = 'all'; submitted = null; render(); };
$('filter').onchange = history;
$('close').onclick = () => $('dialog').close();
$('pay').onclick = () => {
  $('form').reset();
  $('contacts').replaceChildren(...Object.keys(state.accounts).filter(n => n !== current).map(n => new Option(n,n)));
  panel('form','Pagar com ' + current);
  $('target').focus();
};
$('back').onclick = () => panel('form','Pagar com ' + current);
$('form').onsubmit = e => {
  e.preventDefault();
  const raw = $('target').value.trim();
  const target = raw.startsWith('valins:') ? raw.split(':')[1] : raw;
  const dest = state.accounts[target];
  if (!target.startsWith('@') || !dest || target === current) return message('error','Escolha outra conta ativa.');
  if (raw !== target && dest.code !== raw) return message('error','O código não corresponde à conta atual. Peça um novo código.');
  const value = $('value').value.trim();
  if (!/^[0-9]{1,17}([,.][0-9]{1,2})?$/.test(value)) return message('error','Informe um valor como 12,50.');
  const [whole, fraction=''] = value.split(/[,.]/);
  const amount = BigInt(whole)*100n + BigInt(fraction.padEnd(2,'0'));
  if (!amount || amount > BigInt(account().balance)) return message('error','Valor zero ou saldo insuficiente.');
  review = {source:current,target,value,ledger:state.ledger};
  $('summary').textContent = fmt(amount) + (amount === 100n ? ' valim' : ' valins') + ' para ' + target;
  $('detail').textContent = 'De ' + current + ' · Sem tarifa. Confira a carteira de destino ' + dest.wallet + '.';
  $('closing').hidden = String(amount) !== account().balance;
  $('confirm').textContent = account().demo ? 'Confirmar pagamento' : 'Preparar assinatura';
  panel('review','Confira os dados');
};
$('confirm').onclick = async () => {
  if (sending) return;
  if (review.ledger !== state.ledger) return message('error','Os saldos ou as contas mudaram. Revise novamente.');
  const from = account().instance, to = state.accounts[review.target].instance;
  const [whole, fraction=''] = review.value.split(/[,.]/);
  const amount = String(BigInt(whole)*100n + BigInt(fraction.padEnd(2,'0')));
  sending = true;
  $('confirm').disabled = $('back').disabled = true;
  try {
    const res = await fetch('/pay',{method:'POST',headers:{'Content-Type':'application/json','X-Valins':state.token},body:JSON.stringify(review)});
    const result = await res.json();
    if (!res.ok) return message('error',result.error);
    if (result.command) {
      share('Assine no terminal','Na pasta do projeto, execute o comando abaixo. Confira o destino e o valor antes de digitar a senha no terminal.',result.command);
    } else {
      submitted = {id:result.id,from};
      state.pending = [result.height];
      $('dialog').close();
    }
  } catch {
    message('error','Resposta indisponível. Confira o extrato antes de repetir.');
  } finally {
    sending = false;
    $('back').disabled = false;
    render();
  }
};
function share(title,instruction,code,qr=false) {
  $('instruction').textContent = instruction;
  $('code').value = code;
  $('qr').hidden = !qr;
  if (qr) $('qr').src = '/qr?name=' + encodeURIComponent(current) + '&code=' + encodeURIComponent(code);
  $('copy').textContent = qr ? 'Copiar código' : 'Copiar comando';
  panel('share', title);
}
$('receive').onclick = () => share('Receber em ' + current,'Compartilhe o QR Code ou cole o código no campo de destinatário da carteira Valins.',account().code,true);
$('copy').onclick = async () => {
  try { await navigator.clipboard.writeText($('code').value); $('copy').textContent = 'Copiado'; }
  catch { $('code').select(); message('error','Selecione e copie o texto acima.'); }
};
refresh();
