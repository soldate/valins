'use strict';
(() => {
  const modal = $('monitor');
  const seconds = ms => (ms / 1000).toLocaleString('pt-BR', {maximumFractionDigits: 1}) + ' s';
  const text = (id, value) => { $(id).textContent = value; };
  let timer, generation = 0, previous, frozen = false;

  function showBlock(b, confirmed, checkpoint) {
    const enough = BigInt(b.support) >= BigInt(b.quorum);
    const waiting = !confirmed && b.elapsed >= b.tally && !enough;
    const talking = b.elapsed < b.maturity;
    const phase = confirmed ? 'Confirmado' : waiting ? 'Sem quórum' :
      talking ? 'Em discussão' : enough ? 'Quórum atingido' : 'Em votação';
    text('blockName', 'Bloco #' + b.height + ' · Turno ' + b.turn + '/4');
    text('blockState', phase);
    $('blockState').classList.toggle('stalled', waiting);
    $('clock').max = b.tally;
    $('clock').value = confirmed ? b.tally : Math.min(b.elapsed, b.tally);
    text('voteTime', 'Opiniões até ' + seconds(b.maturity));
    text('endTime', 'Votação de ' + seconds(b.maturity) + ' a ' + seconds(b.tally));
    text('explain', confirmed ? 'O bloco entrou no checkpoint. As operações já fazem parte dos saldos.' :
      waiting ? 'Confirmações suspensas. O nó continua aguardando votos.' :
      talking ? 'Votação definitiva em ' + seconds(b.maturity - b.elapsed) + '.' :
      enough ? 'Maioria alcançada. Ainda falta a apuração para atualizar os saldos.' :
      'O nó está reunindo votos definitivos. Cada voto pesa pelo saldo representado.');
    text('support', fmt(b.support) + ' de ' + fmt(b.supply));
    $('weight').max = Number(b.supply);
    $('weight').value = Number(b.support);
    text('minimum', 'Mínimo de ' + fmt(b.quorum) + ' valins' +
      (enough ? ' · Atingido' : ' · Faltam ' + fmt(BigInt(b.quorum) - BigInt(b.support))));
    const rows = Object.entries(b.weights).map(([name, value]) => {
      const tr = document.createElement('tr');
      const mark = list => list.includes(name) ? '✓' : '—';
      const cells = [name.toUpperCase(),fmt(value),mark(b.opinions),mark(b.votes)];
      for (const cell of cells) {
        const td = tr.insertCell();
        td.textContent = cell;
        if (cell === '✓') {
          td.className = 'seen';
          td.setAttribute('aria-label','Recebido');
        }
      }
      return tr;
    });
    $('participants').replaceChildren(...rows);
    const ops = b.operations.map(op => op.representative ?
      op.sender + ' escolheu ' + op.representative.toUpperCase() + ' como representante' :
      op.registration ? 'Registro de ' + op.registration + ' · −1 valim' : op.sender + ' → ' + op.receiver + ' · ' + fmt(op.amount) + (op.amount === '100' ? ' valim' : ' valins'));
    text('operations', ops.join('\n') || 'Bloco vazio');
    const upcoming = state?.pending[0];
    message('scheduled', !confirmed && upcoming > b.height ? 'Há um pedido agendado para o bloco #' + upcoming + '.' : '');
    text('checkpoint', 'Checkpoint #' + checkpoint + ' · Hash do bloco exibido ' + b.digest.slice(0,12) + '…');
  }

  function stop() {
    generation++;
    clearTimeout(timer);
  }
  function follow() {
    stop();
    const id = generation;
    frozen = false;
    previous = null;
    $('freeze').disabled = true;
    text('freeze','Ver último confirmado');
    $('observations').hidden = true;
    message('monitorError','Consultando o nó…');
    async function poll() {
      try {
        const res = await fetch('/blocks?node=' + $('observer').value,{signal:AbortSignal.timeout(4000)});
        if (!res.ok) throw Error();
        const data = await res.json();
        if (id !== generation) return;
        previous = data.last_block;
        $('freeze').disabled = !previous;
        text('freeze', previous ? 'Ver #' + previous.height + ' confirmado' : 'Sem bloco anterior');
        message('monitorError','');
        $('observations').hidden = false;
        showBlock(data.block,false,data.height);
      } catch {
        if (id !== generation) return;
        $('observations').hidden = true;
        $('freeze').disabled = true;
        message('monitorError','Sem resposta deste nó. Tentando novamente. Você também pode escolher outro nó.');
      }
      if (id === generation) timer = setTimeout(poll,300);
    }
    poll();
  }
  $('watch').disabled = false;
  $('watch').onclick = () => {
    $('observer').value = state?.observer || 'n1';
    modal.showModal();
    follow();
  };
  $('freeze').onclick = () => {
    if (frozen) return follow();
    if (!previous) return;
    stop();
    frozen = true;
    text('freeze','Voltar ao vivo');
    showBlock(previous,true,previous.height);
  };
  $('observer').onchange = follow;
  $('dismiss').onclick = () => modal.close();
  modal.onclose = stop;
})();
