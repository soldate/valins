'use strict';
(() => {
  let frames, index = 0, simulation = false, timer, pinned = null, tracked = null;
  const text = (id, value) => { $(id).textContent = value; };
  const phase = b => {
    if (b.elapsed >= b.tally && BigInt(b.support) < BigInt(b.quorum)) return 'Sem quórum';
    if (b.elapsed < b.maturity) return 'Discussão';
    return BigInt(b.support) >= BigInt(b.quorum) ? 'Com quórum' : 'Votação';
  };
  function liveBlock(height) {
    const confirmed = height <= state.height;
    const currentBlock = state.blocks?.find(b => b.height === height);
    const b = currentBlock ? currentBlock : state.last_block?.height === height ? state.last_block : null;
    const operations = confirmed ? state.events.filter(e => e.height === height) :
      currentBlock ? b.operations : (state.queued || []).filter(e => e.height === height);
    const label = confirmed ? 'Confirmado' : currentBlock ? (phase(b) === 'Sem quórum' ? 'Sem quórum' : 'Turno ' + b.turn + '/4') :
      state.pending.includes(height) ? 'Agendado' : 'Próximo';
    const kind = confirmed ? 'done' : currentBlock ? label === 'Sem quórum' ? 'halt' : 'active' : 'future';
    let detail = confirmed ? 'Já faz parte do saldo consolidado.' :
      currentBlock ? 'Aguardando a apuração definitiva.' : 'Esta altura ainda não está em votação.';
    if (b) detail += (b.turn < 4 ? ' Apoio provisório de ' + fmt(b.provisional) : ' Apoio definitivo de ' + fmt(b.support)) + ' valins. Mínimo de ' + fmt(b.quorum) + '.';
    if (b?.size) detail += ' O bloco ocupa ' + b.size.toLocaleString('pt-BR') + ' bytes do limite de 2 MiB.';
    if (kind === 'halt') detail = 'Checkpoint parado. Aguardando mais votos para alcançar ' + fmt(b.quorum) + ' valins.';
    return {height, label, kind, operations, detail,
      caption: operations.length ? (operations.length === 1 ? '1 operação' : operations.length + ' operações') :
        kind === 'future' ? 'Na fila' : 'Vazio'};
  }
  function simBlock(height, frame) {
    const block = frame.blocks.find(b => b.height === height);
    if (!block) return {height, kind:'done', label:height ? 'Confirmado' : 'Gênese',
      caption:'Checkpoint', detail:height ? 'Aprovado aos ' + ((height + 3) * 15) + ' s virtuais.' : 'Estado inicial da simulação.'};
    const final = block.turn === 4;
    return {height, kind:final ? 'final' : 'active', label:'Turno ' + block.turn + '/4',
      caption:block.support + '% de apoio', detail: (final ? 'Voto definitivo. ' : 'Voto provisório. ') +
        'Apoio de ' + block.support + '% ao ramo preferido. Apuração aos ' + ((height + 3) * 15) + ' s virtuais.'};
  }
  function inspect(block) {
    $('inspection').hidden = false;
    $('unpin').hidden = pinned === null;
    text('selectedTitle', 'Bloco #' + block.height + ' · ' + block.label);
    text('reason',block.detail);
    const operations = block.operations || [];
    const descriptions = operations.map(op => op.change || op.representative ?
      op.sender + ' · Troca de representante' :
      op.registration ? 'Registro de ' + op.registration + ' · −1 valim' : op.sender + ' → ' + op.receiver + ' · ' + fmt(op.amount) + (op.amount === '100' ? ' valim' : ' valins'));
    text('movement', descriptions.join('\n') || (simulation ? '' :
      block.kind === 'future' ? 'Nenhuma operação recebida até agora.' : 'Sem operações neste bloco.'));
  }
  function draw() {
    if (simulation && !frames) return;
    if (!simulation && (!online || !state?.block)) {
      text('anchor','Aguardando conexão');
      text('viewLabel','');
      $('track').replaceChildren();
      $('inspection').hidden = true;
      return;
    }
    const frame = simulation ? frames[index] : null;
    const checkpoint = frame ? frame.checkpoint : state.height;
    text('anchor','Checkpoint #' + checkpoint);
    text('viewLabel', frame ? 'Tempo virtual' : 'Visão de ' + state.observer.toUpperCase() + ' · ' + state.candidates + (state.candidates === 1 ? ' proposta' : ' propostas'));
    const blocks = [];
    if (frame) {
      text('virtualTime',frame.time / 1000 + ' s');
      $('step').value = index;
      for (let h=checkpoint; h<=frame.blocks.at(-1).height; h++) blocks.push(simBlock(h,frame));
    } else {
      if (state.pending.length) tracked = state.queued.find(e => e.source === account().instance)?.height ?? state.pending[0];
      if (tracked && tracked < checkpoint - 2) tracked = null;
      const end = Math.max(state.blocks?.at(-1)?.height || checkpoint + 1, tracked || 0);
      for (let h=Math.max(1,checkpoint); h<=end; h++) blocks.push(liveBlock(h));
    }
    const height = pinned ?? (frame ? checkpoint + 1 : tracked ?? checkpoint + 1);
    const selected = blocks.find(b => b.height === height) || (frame ? simBlock(height,frame) : liveBlock(height));
    const track = $('track');
    const focused = document.activeElement?.dataset.height;
    track.replaceChildren(...blocks.map(block => {
      const button = document.createElement('button');
      button.className = 'tile ' + block.kind;
      button.dataset.height = block.height;
      button.setAttribute('aria-pressed', String(block.height === height));
      for (const [tag, label] of [['strong','#' + block.height],['span',block.label],['small',block.caption]]) {
        const line = document.createElement(tag);
        line.textContent = label;
        button.append(line);
      }
      button.onclick = () => { pinned = block.height; draw(); };
      return button;
    }));
    if (focused) track.querySelector('[data-height="' + focused + '"]')?.focus({preventScroll:true});
    inspect(selected);
  }
  function pause() {
    clearInterval(timer);
    timer = null;
    text('play', index === frames?.length - 1 ? 'Repetir' : 'Iniciar');
  }
  function play() {
    if (!frames || timer || !simulation) return;
    if (index === frames.length - 1) { index = 0; pinned = null; }
    text('play','Pausar');
    draw();
    timer = setInterval(() => {
      index++;
      draw();
      if (index === frames.length - 1) pause();
    },1000);
  }
  function mode(sim) {
    pause();
    simulation = sim;
    pinned = null;
    $('liveTab').setAttribute('aria-pressed',String(!sim));
    $('simTab').setAttribute('aria-pressed',String(sim));
    $('player').hidden = !sim;
    $('track').classList.toggle('example',sim);
    draw();
  }
  $('simTab').onclick = async () => {
    if (!frames) {
      try {
        const res = await fetch('/timeline');
        if (!res.ok) throw Error();
        frames = await res.json();
        $('step').max = frames.length - 1;
      } catch {
        text('viewLabel','Simulação indisponível');
        return;
      }
    }
    index = 0;
    mode(true);
    play();
  };
  $('liveTab').onclick = () => mode(false);
  $('unpin').onclick = () => { pinned = null; draw(); };
  $('play').onclick = () => timer ? pause() : play();
  $('step').oninput = () => {
    index = Number($('step').value);
    if (pinned > frames[index].blocks.at(-1).height) pinned = null;
    pause();
    draw();
  };
  window.inspectHeight = height => {
    mode(false);
    pinned = height;
    draw();
    $('inspection').scrollIntoView({block:'center'});
  };
  window.addEventListener('chainupdate',() => { if (!simulation) draw(); });
  draw();
})();
