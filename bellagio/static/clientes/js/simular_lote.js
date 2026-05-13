/**
 * Simulador de preço — tela do produtor.
 *
 * Estado mínimo no cliente; backend é a fonte da verdade do cálculo.
 * - escolha de qualidade preenche o lado padrão (a partir de qualidades_json embutido)
 * - cada edição no lado produtor dispara fetch debounced ao endpoint /simular/
 * - botão salvar persiste em SimulacaoPreco via /salvar/
 */
(function () {
  'use strict';

  const cfg = window.SIM_CONFIG;
  if (!cfg) return;

  const els = {
    qualidadeSelect: document.getElementById('sim-qualidade'),
    loteSelect: document.getElementById('sim-lote'),
    inputs: {
      peneira_17: document.getElementById('sim-input-peneira_17'),
      catacao: document.getElementById('sim-input-catacao'),
      fundo: document.getElementById('sim-input-fundo'),
      broca: document.getElementById('sim-input-broca'),
      impureza: document.getElementById('sim-input-impureza'),
    },
    bebidasContainer: document.getElementById('sim-bebidas-produtor'),
    padrao: {
      peneira_17: document.getElementById('sim-padrao-peneira_17'),
      catacao: document.getElementById('sim-padrao-catacao'),
      fundo: document.getElementById('sim-padrao-fundo'),
      broca: document.getElementById('sim-padrao-broca'),
      impureza: document.getElementById('sim-padrao-impureza'),
    },
    bebidasPadraoContainer: document.getElementById('sim-bebidas-padrao'),
    deltas: {
      peneira_17: document.getElementById('sim-delta-peneira_17'),
      catacao: document.getElementById('sim-delta-catacao'),
      fundo: document.getElementById('sim-delta-fundo'),
      broca: document.getElementById('sim-delta-broca'),
      impureza: document.getElementById('sim-delta-impureza'),
    },
    precoPadrao: document.getElementById('sim-preco-padrao'),
    precoProdutor: document.getElementById('sim-preco-produtor'),
    precoDelta: document.getElementById('sim-preco-delta'),
    precoDeltaSub: document.getElementById('sim-preco-delta-sub'),
    btnReset: document.getElementById('sim-btn-reset'),
    btnSalvar: document.getElementById('sim-btn-salvar'),
    bannerCotacao: document.getElementById('sim-banner-cotacao'),
    bannerModoFixo: document.getElementById('sim-banner-modo-fixo'),
  };

  const HIGHER_IS_BETTER = new Set(['peneira_17']);
  const ATRIBUTOS = ['peneira_17', 'catacao', 'fundo', 'broca', 'impureza'];

  const state = {
    qualidadeId: null,
    qualidade: null,
    inputs: { peneira_17: null, catacao: null, fundo: null, broca: null, impureza: null },
    bebidas: [],
    ultimoResultado: null,
  };

  const fmtBRL = new Intl.NumberFormat('pt-BR', {
    style: 'currency', currency: 'BRL', minimumFractionDigits: 2, maximumFractionDigits: 2,
  });
  const fmtNumber2 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  function debounce(fn, wait) {
    let t;
    return function () {
      const args = arguments;
      clearTimeout(t);
      t = setTimeout(() => fn.apply(null, args), wait);
    };
  }

  function getCookie(name) {
    const m = document.cookie.match(new RegExp('(?:^|;\\s*)' + name + '=([^;]+)'));
    return m ? decodeURIComponent(m[1]) : '';
  }

  function setEmpty(el) {
    if (!el) return;
    el.textContent = '—';
    el.classList.add('is-empty');
  }

  function setNumber(el, valor, sufixo) {
    if (!el) return;
    if (valor === null || valor === undefined || Number.isNaN(valor)) {
      setEmpty(el);
      return;
    }
    el.classList.remove('is-empty');
    el.textContent = fmtNumber2.format(valor) + (sufixo || '');
  }

  function setPreco(el, valor) {
    if (!el) return;
    if (valor === null || valor === undefined || Number.isNaN(valor)) {
      el.textContent = '—';
      el.classList.add('is-empty');
      return;
    }
    const novo = fmtBRL.format(valor);
    if (el.textContent !== novo && !el.classList.contains('is-empty')) {
      el.classList.remove('is-pulsing');
      // reflow para re-disparar a animação
      void el.offsetWidth;
      el.classList.add('is-pulsing');
    }
    el.classList.remove('is-empty');
    el.textContent = novo;
  }

  function preencherLadoPadrao(qualidade) {
    if (!qualidade) {
      ATRIBUTOS.forEach((a) => setEmpty(els.padrao[a]));
      renderBebidasPadrao([]);
      els.bannerModoFixo.classList.remove('is-visible');
      return;
    }
    setNumber(els.padrao.peneira_17, qualidade.peneira_17_padrao, ' %');
    setNumber(els.padrao.catacao, qualidade.catacao_padrao, ' %');
    setNumber(els.padrao.fundo, qualidade.fundo_padrao, ' %');
    setNumber(els.padrao.broca, qualidade.broca_padrao, ' %');
    setNumber(els.padrao.impureza, qualidade.impureza_padrao, ' %');
    renderBebidasPadrao(qualidade.bebidas_padrao || []);

    if (qualidade.usar_base_saca_fixa) {
      els.bannerModoFixo.classList.add('is-visible');
    } else {
      els.bannerModoFixo.classList.remove('is-visible');
    }
  }

  function renderBebidasPadrao(codigos) {
    if (!els.bebidasPadraoContainer) return;
    if (!codigos.length) {
      els.bebidasPadraoContainer.innerHTML = '<span class="sim-value is-empty">—</span>';
      return;
    }
    els.bebidasPadraoContainer.innerHTML = codigos
      .map((c) => `<span class="sim-bebida-chip is-readonly is-checked">${c}</span>`)
      .join('');
  }

  function renderBebidasProdutor() {
    if (!els.bebidasContainer) return;
    const tipos = cfg.tiposBebida || [];
    const checked = new Set(state.bebidas);
    els.bebidasContainer.innerHTML = tipos
      .map((t) => {
        const isCk = checked.has(t.codigo) ? 'is-checked' : '';
        return (
          '<label class="sim-bebida-chip ' + isCk + '" data-codigo="' + t.codigo + '">' +
          '<input type="checkbox" value="' + t.codigo + '"' + (checked.has(t.codigo) ? ' checked' : '') + '>' +
          t.codigo +
          '</label>'
        );
      })
      .join('');
  }

  function calcularDeltas() {
    if (!state.qualidade) {
      ATRIBUTOS.forEach((a) => {
        const el = els.deltas[a];
        if (!el) return;
        el.textContent = '—';
        el.className = 'sim-delta is-empty';
      });
      return;
    }
    ATRIBUTOS.forEach((attr) => {
      const el = els.deltas[attr];
      if (!el) return;
      const valorProdutor = state.inputs[attr];
      const valorPadrao = state.qualidade[attr + '_padrao'];
      if (valorProdutor === null || valorProdutor === undefined ||
          valorPadrao === null || valorPadrao === undefined) {
        el.textContent = '—';
        el.className = 'sim-delta is-empty';
        return;
      }
      const diff = Number(valorProdutor) - Number(valorPadrao);
      let classe = 'is-equal';
      if (Math.abs(diff) > 0.001) {
        const melhor = HIGHER_IS_BETTER.has(attr) ? diff > 0 : diff < 0;
        classe = melhor ? 'is-better' : 'is-worse';
      }
      el.className = 'sim-delta ' + classe;
      el.textContent = (diff > 0 ? '+' : '') + fmtNumber2.format(diff);
    });
  }

  function inputsValidos() {
    if (!state.qualidadeId) return false;
    return ATRIBUTOS.some((a) => state.inputs[a] !== null && state.inputs[a] !== undefined && state.inputs[a] !== '');
  }

  function renderResultado(json) {
    state.ultimoResultado = json;
    setPreco(els.precoPadrao, json.padrao && json.padrao.preco_saca);
    setPreco(els.precoProdutor, json.produtor && json.produtor.preco_saca);

    const dif = json.diferenca || { valor: null, percentual: null };
    if (dif.valor === null || dif.valor === undefined) {
      els.precoDelta.textContent = '—';
      els.precoDelta.className = 'value is-empty';
      els.precoDeltaSub.textContent = '';
    } else {
      els.precoDelta.textContent = fmtBRL.format(dif.valor);
      let classe = '';
      if (Math.abs(dif.valor) > 0.001) classe = dif.valor > 0 ? 'is-better' : 'is-worse';
      els.precoDelta.className = 'value ' + classe;
      els.precoDeltaSub.textContent = (dif.percentual >= 0 ? '+' : '') + fmtNumber2.format(dif.percentual) + ' %';
    }

  }

  function payloadAtual() {
    return {
      lote_id: cfg.loteId,
      qualidade_id: state.qualidadeId,
      produtor: {
        peneira_17: state.inputs.peneira_17,
        catacao: state.inputs.catacao,
        fundo: state.inputs.fundo,
        broca: state.inputs.broca,
        impureza: state.inputs.impureza,
        bebidas: state.bebidas,
      },
    };
  }

  async function recalcular() {
    if (!state.qualidadeId) return;
    try {
      const resp = await fetch(cfg.urls.simular, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': getCookie('csrftoken'),
        },
        body: JSON.stringify(payloadAtual()),
      });
      const json = await resp.json();
      if (!resp.ok || !json.success) {
        if (json && json.error && /cota/i.test(json.error)) {
          els.bannerCotacao.classList.add('is-visible');
        }
        return;
      }
      els.bannerCotacao.classList.remove('is-visible');
      renderResultado(json);
    } catch (err) {
      console.error('Falha ao simular:', err);
    }
  }

  const recalcularDebounced = debounce(recalcular, 300);

  function onQualidadeChange() {
    state.qualidadeId = els.qualidadeSelect.value || null;
    state.qualidade = null;
    if (state.qualidadeId) {
      state.qualidade = (cfg.qualidades || []).find((q) => q.id === state.qualidadeId) || null;
    }
    preencherLadoPadrao(state.qualidade);
    calcularDeltas();
    if (!state.qualidadeId) {
      // limpa preço calculado
      setPreco(els.precoPadrao, null);
      setPreco(els.precoProdutor, null);
      els.precoDelta.textContent = '—';
      els.precoDelta.className = 'value is-empty';
      els.precoDeltaSub.textContent = '';
      atualizarBotaoSalvar();
      return;
    }
    recalcular();
    atualizarBotaoSalvar();
  }

  function onInputChange(ev) {
    const attr = ev.target.dataset.attr;
    if (!attr) return;
    const raw = ev.target.value;
    state.inputs[attr] = raw === '' ? null : Number(raw);
    calcularDeltas();
    atualizarBotaoSalvar();
    if (state.qualidadeId) recalcularDebounced();
  }

  function onBebidaToggle(ev) {
    const target = ev.target.closest('input[type="checkbox"]');
    if (!target) return;
    const codigo = target.value;
    const checked = target.checked;
    const setBeb = new Set(state.bebidas);
    if (checked) setBeb.add(codigo);
    else setBeb.delete(codigo);
    state.bebidas = Array.from(setBeb);
    const chip = target.closest('.sim-bebida-chip');
    if (chip) chip.classList.toggle('is-checked', checked);
    if (state.qualidadeId) recalcularDebounced();
  }

  function atualizarBotaoSalvar() {
    if (!els.btnSalvar) return;
    els.btnSalvar.disabled = !inputsValidos();
  }

  function resetar() {
    ATRIBUTOS.forEach((a) => {
      state.inputs[a] = null;
      if (els.inputs[a]) els.inputs[a].value = '';
    });
    state.bebidas = [];
    renderBebidasProdutor();
    calcularDeltas();
    setPreco(els.precoProdutor, null);
    els.precoDelta.textContent = '—';
    els.precoDelta.className = 'value is-empty';
    els.precoDeltaSub.textContent = '';
    atualizarBotaoSalvar();
    if (state.qualidadeId) recalcular();
  }

  async function salvar() {
    if (!inputsValidos()) return;
    els.btnSalvar.disabled = true;
    const original = els.btnSalvar.textContent;
    els.btnSalvar.textContent = 'Salvando...';
    try {
      const resp = await fetch(cfg.urls.salvar, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': getCookie('csrftoken'),
        },
        body: JSON.stringify(payloadAtual()),
      });
      const json = await resp.json();
      if (resp.ok && json.success) {
        els.btnSalvar.textContent = '✓ Salvo';
        setTimeout(() => {
          els.btnSalvar.textContent = original;
          els.btnSalvar.disabled = false;
        }, 1800);
      } else {
        els.btnSalvar.textContent = original;
        els.btnSalvar.disabled = false;
        alert('Erro ao salvar: ' + (json.error || 'desconhecido'));
      }
    } catch (err) {
      els.btnSalvar.textContent = original;
      els.btnSalvar.disabled = false;
      alert('Erro de rede ao salvar.');
    }
  }

  function onTrocarLote() {
    const novoLoteId = els.loteSelect.value;
    if (!novoLoteId || novoLoteId === cfg.loteId) return;
    const url = cfg.urls.simularLoteTpl.replace('__id__', novoLoteId);
    window.location.href = url;
  }

  function init() {
    renderBebidasProdutor();
    if (els.qualidadeSelect) els.qualidadeSelect.addEventListener('change', onQualidadeChange);
    if (els.loteSelect) els.loteSelect.addEventListener('change', onTrocarLote);
    ATRIBUTOS.forEach((a) => {
      const el = els.inputs[a];
      if (el) el.addEventListener('input', onInputChange);
    });
    if (els.bebidasContainer) els.bebidasContainer.addEventListener('change', onBebidaToggle);
    if (els.btnReset) els.btnReset.addEventListener('click', resetar);
    if (els.btnSalvar) els.btnSalvar.addEventListener('click', salvar);
    atualizarBotaoSalvar();
    if (!cfg.cotacoesDisponiveis) {
      els.bannerCotacao.classList.add('is-visible');
    }
  }

  document.addEventListener('DOMContentLoaded', init);
})();
