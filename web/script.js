/* Banco de Questões: gerador de simulados em PDF. */

const estado = {
    modo: 'edital',
    concurso: '',
    cargo: '',
    pesos: {},
    disponivel: {},
    quantidades: {},
    memoria: {}, // última quantidade de cada matéria, para remarcar sem perder o número
    banca: '',
    opcoes: null,
    formato: 'multipla_escolha',
    incluirAutorais: false,
    filtroConcurso: null,
    filtroCargo: null,
    materia: '',
    qtdTreino: 30,
    todasMaterias: [],
    statsBanco: {},
    autorais: { total: 0, por_materia: {} },
    disponivelFiltro: {},
    gerando: false,
    ultimoCargoPedido: 0,
    verTodosRecentes: false,
};

const RECENTES_VISIVEIS = 5;

const $ = (id) => document.getElementById(id);
const numero = (n) => Number(n).toLocaleString('pt-BR');
const plural = (n, um, varios) => `${numero(n)} ${n === 1 ? um : varios}`;

function guardar(chave, valor) {
    try {
        if (valor === null || valor === '') localStorage.removeItem(chave);
        else localStorage.setItem(chave, valor);
    } catch { /* navegador sem armazenamento: só não lembra a escolha */ }
}

function lembrar(chave) {
    try {
        return localStorage.getItem(chave);
    } catch {
        return null;
    }
}

async function api(url, opcoes) {
    const resp = await fetch(url, opcoes);
    if (!resp.ok) {
        let detalhe = `Erro ${resp.status}`;
        try {
            detalhe = (await resp.json()).detail || detalhe;
        } catch { /* resposta sem JSON: fica o código */ }
        throw new Error(detalhe);
    }
    return resp.json();
}

document.addEventListener('DOMContentLoaded', () => {
    iniciarTema();
    ligarEventos();
    estado.incluirAutorais = lembrar('bq_autorais') === '1';
    $('incluir-autorais').checked = estado.incluirAutorais;

    carregarConcursos();
    carregarTodasMaterias();
    carregarBanco();
    carregarAutorais();
    carregarRecentes();
    atualizarResumo();
    setInterval(verificarConexao, 20000);
});

/* Tema */
function iniciarTema() {
    // Escuro é o padrão; o claro só vale se a pessoa escolheu.
    aplicarTema(lembrar('bq_theme') === 'light' ? 'light' : 'dark');
    $('theme-toggle').addEventListener('click', () => {
        const atual = document.documentElement.getAttribute('data-theme');
        aplicarTema(atual === 'dark' ? 'light' : 'dark');
    });
}

function aplicarTema(tema) {
    document.documentElement.setAttribute('data-theme', tema);
    guardar('bq_theme', tema);
    $('theme-toggle').textContent = tema === 'dark' ? 'Tema claro' : 'Tema escuro';
    document.querySelector('meta[name="theme-color"]')
        .setAttribute('content', tema === 'dark' ? '#080c14' : '#f4f6fb');
}

async function verificarConexao() {
    try {
        const resp = await fetch('/api/orgaos', { cache: 'no-store' });
        $('connection-status').hidden = resp.ok;
    } catch {
        $('connection-status').hidden = false;
    }
}

/* Eventos */
function ligarEventos() {
    $('tab-edital').addEventListener('click', () => trocarModo('edital'));
    $('tab-materia').addEventListener('click', () => trocarModo('materia'));

    $('orgao').addEventListener('change', (e) => aoTrocarConcurso(e.target.value));
    $('cargo').addEventListener('change', (e) => aoTrocarCargo(e.target.value));

    $('preenche-prova').addEventListener('click', () => preencher((peso) => peso));
    $('preenche-metade').addEventListener('click', () => preencher((peso) => Math.max(1, Math.round(peso / 2))));
    $('preenche-limpar').addEventListener('click', () => preencher(() => 0));
    $('distribuir-aplicar').addEventListener('click', distribuir);

    $('filtro-concurso-materia').addEventListener('change', (e) => aoTrocarFiltro(e.target.value));
    $('filtro-cargo-materia').addEventListener('change', (e) => carregarMateriasDoFiltro(e.target.value));
    $('materia-select').addEventListener('change', (e) => {
        estado.materia = e.target.value;
        atualizarDisponivelTreino();
        atualizarResumo();
    });
    $('quantidade').addEventListener('input', (e) => {
        estado.qtdTreino = Math.max(0, parseInt(e.target.value, 10) || 0);
        atualizarResumo();
    });
    $('atalhos-treino').addEventListener('click', (e) => {
        if (!e.target.dataset.qtd) return;
        estado.qtdTreino = parseInt(e.target.dataset.qtd, 10);
        $('quantidade').value = estado.qtdTreino;
        atualizarResumo();
    });

    document.querySelectorAll('input[name="formato_layout"]').forEach((radio) => {
        radio.addEventListener('change', (e) => {
            estado.formato = e.target.value;
        });
    });

    $('incluir-autorais').addEventListener('change', (e) => {
        estado.incluirAutorais = e.target.checked;
        guardar('bq_autorais', e.target.checked ? '1' : null);
        carregarTodasMaterias();
        renderizarQuadro();
        atualizarDisponivelTreino();
        atualizarResumo();
    });

    $('btn-gerar').addEventListener('click', gerar);
    $('btn-atualizar-recentes').addEventListener('click', carregarRecentes);
    $('btn-liberar-usadas').addEventListener('click', liberarUsadas);
}

function trocarModo(modo) {
    estado.modo = modo;
    const edital = modo === 'edital';
    $('tab-edital').classList.toggle('ativo', edital);
    $('tab-materia').classList.toggle('ativo', !edital);
    $('tab-edital').setAttribute('aria-selected', String(edital));
    $('tab-materia').setAttribute('aria-selected', String(!edital));
    $('section-edital').hidden = !edital;
    $('section-materia').hidden = edital;
    mostrarQuadro();
    atualizarResumo();
}

/* Concurso e cargo */
function nomeDoConcurso(slug) {
    const nomes = {
        bacen: 'Banco Central',
        banco_brasil: 'Banco do Brasil',
        correios: 'Correios',
        cristalina: 'Câmara de Cristalina/GO',
        dpdf: 'Defensoria Pública do DF',
        inss: 'INSS',
        pcdf: 'Polícia Civil do DF',
        pmdf: 'Polícia Militar do DF',
        prf: 'Polícia Rodoviária Federal',
        receita_federal: 'Receita Federal',
        sedes_df: 'SEDES/DF',
    };
    return nomes[slug] || slug.replace(/_/g, ' ').toUpperCase();
}

function preencherSelect(select, itens, vazio) {
    select.replaceChildren();
    if (vazio !== undefined) select.add(new Option(vazio, ''));
    itens.forEach(([valor, texto]) => select.add(new Option(texto, valor)));
}

async function carregarConcursos() {
    try {
        const { orgaos } = await api('/api/orgaos');
        const itens = orgaos.map((slug) => [slug, nomeDoConcurso(slug)]);
        preencherSelect($('orgao'), itens, 'Escolha um concurso');
        itens.forEach(([valor, texto]) => $('filtro-concurso-materia').add(new Option(texto, valor)));

        const salvo = lembrar('bq_concurso');
        if (salvo && orgaos.includes(salvo)) {
            $('orgao').value = salvo;
            aoTrocarConcurso(salvo, lembrar('bq_cargo'));
        }
    } catch (erro) {
        preencherSelect($('orgao'), [], 'Não foi possível carregar');
        avisarErro(`Não foi possível carregar os concursos: ${erro.message}`);
    }
}

async function aoTrocarConcurso(concurso, cargoSalvo) {
    estado.concurso = concurso;
    estado.cargo = '';
    estado.pesos = {};
    estado.quantidades = {};
    guardar('bq_concurso', concurso);
    $('stats-section').hidden = true;
    $('cargo-group').hidden = !concurso;
    atualizarResumo();
    if (!concurso) return;

    try {
        const { cargos } = await api(`/api/cargos/${concurso}`);
        preencherSelect($('cargo'), cargos.map((c) => [c, c]));
        const escolhido = cargos.includes(cargoSalvo) ? cargoSalvo : cargos[0];
        $('cargo').value = escolhido;
        await aoTrocarCargo(escolhido);
    } catch (erro) {
        avisarErro(`Não foi possível carregar os cargos: ${erro.message}`);
    }
}

async function aoTrocarCargo(cargo) {
    const pedido = ++estado.ultimoCargoPedido;
    estado.cargo = cargo;
    guardar('bq_cargo', cargo);
    $('resumo-geracao').className = 'resumo';
    $('resumo-geracao').textContent = 'Contando as questões do banco...';
    const base = `/api/materias/${estado.concurso}/${encodeURIComponent(cargo)}`;
    const urlDisponivel = `/api/edital/${estado.concurso}/${encodeURIComponent(cargo)}/disponibilidade`;
    try {
        const [dados, disponivel] = await Promise.all([api(base), api(urlDisponivel)]);
        if (pedido !== estado.ultimoCargoPedido) return; // o usuário já trocou de novo

        estado.pesos = dados.pesos || {};
        estado.disponivel = disponivel;
        estado.banca = dados.banca || '';
        estado.opcoes = dados.opcoes || null;
        estado.quantidades = { ...estado.pesos };
        estado.memoria = { ...estado.pesos };

        const certoErrado = (dados.formato || '').toLowerCase().includes('certo');
        selecionarFormato(certoErrado ? 'certo_errado' : 'multipla_escolha');

        const partes = [estado.banca, plural(dados.total_questoes, 'questão', 'questões')];
        if (estado.opcoes) partes.push(`${estado.opcoes} alternativas`);
        $('quadro-detalhe').textContent = partes.filter(Boolean).join(', ');
        mostrarQuadro();
        renderizarQuadro();
        atualizarResumo();
    } catch (erro) {
        avisarErro(`Não foi possível carregar o edital: ${erro.message}`);
    }
}

function mostrarQuadro() {
    $('stats-section').hidden = estado.modo !== 'edital' || !Object.keys(estado.pesos).length;
}

function selecionarFormato(formato) {
    estado.formato = formato;
    const radio = document.querySelector(`input[name="formato_layout"][value="${formato}"]`);
    if (radio) radio.checked = true;
}

/* Quadro da prova */
function disponivelDe(materia) {
    const info = estado.disponivel[materia] || { reais: 0, com_gabarito: 0, autorais: 0 };
    return info.reais + (estado.incluirAutorais ? info.autorais : 0);
}

function faltaDe(materia) {
    return Math.max(0, (estado.quantidades[materia] || 0) - disponivelDe(materia));
}

function renderizarQuadro() {
    const corpo = $('quadro-corpo');
    corpo.replaceChildren();
    Object.entries(estado.pesos).forEach(([materia, peso]) => corpo.appendChild(linhaDoQuadro(materia, peso)));
    atualizarTotais();
}

function celula(classe, rotulo) {
    const td = document.createElement('td');
    td.className = classe;
    if (rotulo) td.dataset.rotulo = rotulo;
    return td;
}

function linhaDoQuadro(materia, peso) {
    const linha = document.createElement('tr');
    linha.dataset.materia = materia;
    const info = estado.disponivel[materia] || { reais: 0, com_gabarito: 0, autorais: 0 };

    // Matéria
    const tdMateria = celula('col-materia');
    const rotulo = document.createElement('label');
    rotulo.className = 'materia-opcao';
    const marca = document.createElement('input');
    marca.type = 'checkbox';
    marca.checked = (estado.quantidades[materia] || 0) > 0;
    marca.addEventListener('change', () => {
        definirQuantidade(materia, marca.checked ? estado.memoria[materia] || peso : 0);
    });
    const textos = document.createElement('span');
    const nome = document.createElement('span');
    nome.className = 'materia-nome';
    nome.textContent = materia;
    textos.appendChild(nome);
    if (info.reais > info.com_gabarito) {
        const nota = document.createElement('span');
        nota.className = 'nota';
        nota.textContent = info.com_gabarito === 0
            ? 'Nenhuma com resposta no banco'
            : `Só ${numero(info.com_gabarito)} com resposta no banco`;
        textos.appendChild(nota);
    }
    rotulo.append(marca, textos);
    tdMateria.appendChild(rotulo);

    // Na prova e no banco
    const tdProva = celula('col-numero', 'Na prova');
    tdProva.textContent = numero(peso);
    const tdBanco = celula('col-numero coluna-banco', 'No banco');
    tdBanco.textContent = numero(disponivelDe(materia));

    // Neste simulado
    const tdQtd = celula('col-simulado');
    const ajuste = document.createElement('div');
    ajuste.className = 'ajuste';
    const menos = botaoAjuste('−', `Menos questões de ${materia}`, () => {
        definirQuantidade(materia, (estado.quantidades[materia] || 0) - 1);
    });
    const campo = document.createElement('input');
    campo.type = 'number';
    campo.min = '0';
    campo.max = '500';
    campo.inputMode = 'numeric';
    campo.value = estado.quantidades[materia] || 0;
    campo.setAttribute('aria-label', `Questões de ${materia} neste simulado`);
    campo.addEventListener('change', () => definirQuantidade(materia, parseInt(campo.value, 10) || 0));
    const mais = botaoAjuste('+', `Mais questões de ${materia}`, () => {
        definirQuantidade(materia, (estado.quantidades[materia] || 0) + 1);
    });
    ajuste.append(menos, campo, mais);
    const aviso = document.createElement('span');
    aviso.className = 'falta linha-falta-aviso';
    tdQtd.append(ajuste, aviso);

    linha.append(tdMateria, tdProva, tdBanco, tdQtd);
    atualizarLinha(linha, materia);
    return linha;
}

function botaoAjuste(sinal, rotulo, acao) {
    const botao = document.createElement('button');
    botao.type = 'button';
    botao.textContent = sinal;
    botao.setAttribute('aria-label', rotulo);
    botao.addEventListener('click', acao);
    return botao;
}

function definirQuantidade(materia, valor) {
    const n = Math.min(500, Math.max(0, valor));
    estado.quantidades[materia] = n;
    if (n > 0) estado.memoria[materia] = n;
    const linha = [...$('quadro-corpo').rows].find((tr) => tr.dataset.materia === materia);
    if (linha) atualizarLinha(linha, materia);
    atualizarTotais();
}

function atualizarLinha(linha, materia) {
    const n = estado.quantidades[materia] || 0;
    linha.classList.toggle('linha-desmarcada', n === 0);
    linha.querySelector('input[type="checkbox"]').checked = n > 0;
    linha.querySelector('.ajuste input').value = n;
    linha.querySelector('.coluna-banco').textContent = numero(disponivelDe(materia));
    const falta = faltaDe(materia);
    linha.querySelector('.linha-falta-aviso').textContent = falta ? `Faltam ${numero(falta)}` : '';
}

function atualizarTotais() {
    const total = (lista) => Object.values(lista).reduce((soma, n) => soma + (n || 0), 0);
    $('total-prova').textContent = numero(total(estado.pesos));
    $('total-simulado').textContent = numero(total(estado.quantidades));
    atualizarResumo();
}

function preencher(regra) {
    Object.entries(estado.pesos).forEach(([materia, peso]) => {
        estado.quantidades[materia] = regra(peso);
        if (estado.quantidades[materia] > 0) estado.memoria[materia] = estado.quantidades[materia];
    });
    renderizarQuadro();
}

/* Divide um total entre as matérias marcadas, na proporção da prova. */
function distribuir() {
    const total = parseInt($('distribuir-total').value, 10);
    if (!total || total < 1) {
        $('distribuir-total').focus();
        return;
    }
    let marcadas = Object.keys(estado.pesos).filter((m) => (estado.quantidades[m] || 0) > 0);
    if (marcadas.length === 0) marcadas = Object.keys(estado.pesos);

    const somaPesos = marcadas.reduce((soma, m) => soma + estado.pesos[m], 0);
    const partes = marcadas.map((m) => {
        const exato = (total * estado.pesos[m]) / somaPesos;
        return { materia: m, inteiro: Math.floor(exato), resto: exato - Math.floor(exato) };
    });
    let sobra = total - partes.reduce((soma, p) => soma + p.inteiro, 0);
    [...partes].sort((a, b) => b.resto - a.resto).forEach((parte) => {
        if (sobra > 0) {
            parte.inteiro += 1;
            sobra -= 1;
        }
    });

    Object.keys(estado.pesos).forEach((m) => { estado.quantidades[m] = 0; });
    partes.forEach(({ materia, inteiro }) => {
        estado.quantidades[materia] = inteiro;
        if (inteiro > 0) estado.memoria[materia] = inteiro;
    });
    renderizarQuadro();
}

/* Treino por matéria */
async function carregarTodasMaterias() {
    try {
        const url = estado.incluirAutorais ? '/api/materias/todas?incluir_autorais=true' : '/api/materias/todas';
        estado.todasMaterias = await api(url);
        if (!estado.filtroConcurso) mostrarMateriasNaLista(estado.todasMaterias);
    } catch (erro) {
        console.error('Erro ao carregar matérias:', erro);
    }
}

function mostrarMateriasNaLista(materias) {
    const select = $('materia-select');
    preencherSelect(select, materias.map((m) => [m, m]), 'Escolha uma matéria');
    // A matéria anterior pode não existir na lista nova; não deixa gerar com o nome antigo.
    if (materias.includes(estado.materia)) select.value = estado.materia;
    else estado.materia = '';
    atualizarDisponivelTreino();
    atualizarResumo();
}

async function aoTrocarFiltro(valor) {
    estado.filtroConcurso = valor === 'todas' ? null : valor;
    estado.filtroCargo = null;
    estado.disponivelFiltro = {};
    $('filtro-cargo-group').hidden = true;
    if (!estado.filtroConcurso) {
        mostrarMateriasNaLista(estado.todasMaterias);
        return;
    }
    try {
        const { cargos } = await api(`/api/cargos/${valor}`);
        preencherSelect($('filtro-cargo-materia'), cargos.map((c) => [c, c]));
        $('filtro-cargo-group').hidden = cargos.length < 2;
        if (cargos[0]) await carregarMateriasDoFiltro(cargos[0]);
    } catch (erro) {
        avisarErro(`Não foi possível carregar o concurso: ${erro.message}`);
    }
}

async function carregarMateriasDoFiltro(cargo) {
    estado.filtroCargo = cargo;
    const cargoUrl = encodeURIComponent(cargo);
    try {
        const [dados, disponivel] = await Promise.all([
            api(`/api/materias/${estado.filtroConcurso}/${cargoUrl}`),
            api(`/api/edital/${estado.filtroConcurso}/${cargoUrl}/disponibilidade`),
        ]);
        estado.disponivelFiltro = disponivel;
        mostrarMateriasNaLista(dados.materias || []);
    } catch (erro) {
        avisarErro(`Não foi possível carregar as matérias: ${erro.message}`);
    }
}

function disponivelTreino() {
    const m = estado.materia;
    if (!m) return null;
    if (estado.filtroConcurso) {
        const info = estado.disponivelFiltro[m];
        if (!info) return null;
        return info.reais + (estado.incluirAutorais ? info.autorais : 0);
    }
    const reais = estado.statsBanco[m] ? estado.statsBanco[m].total : 0;
    return reais + (estado.incluirAutorais ? estado.autorais.por_materia[m] || 0 : 0);
}

function atualizarDisponivelTreino() {
    const n = disponivelTreino();
    $('materia-disponivel').textContent = n === null ? '' : `${plural(n, 'questão', 'questões')} no banco`;
}

/* Resumo acima do botão */
function atualizarResumo() {
    const resumo = $('resumo-geracao');
    resumo.className = 'resumo';
    resumo.replaceChildren();

    let total;
    let falta;
    if (estado.modo === 'edital') {
        if (!estado.cargo || !Object.keys(estado.pesos).length) {
            // Cargo escolhido e quadro vazio: as contagens ainda estão chegando.
            resumo.textContent = estado.cargo
                ? 'Contando as questões do banco...'
                : 'Escolha um concurso para montar o simulado.';
            return;
        }
        total = Object.values(estado.quantidades).reduce((soma, n) => soma + (n || 0), 0);
        falta = Object.keys(estado.pesos).reduce((soma, m) => soma + faltaDe(m), 0);
        if (total === 0) {
            resumo.textContent = 'Marque ao menos uma matéria.';
            return;
        }
    } else {
        if (!estado.materia) {
            resumo.textContent = 'Escolha uma matéria para treinar.';
            return;
        }
        total = estado.qtdTreino;
        const noBanco = disponivelTreino();
        falta = noBanco === null ? 0 : Math.max(0, total - noBanco);
    }

    resumo.append(`Simulado com ${plural(total, 'questão', 'questões')}.`);
    if (falta > 0) {
        const aviso = document.createElement('span');
        aviso.className = 'falta';
        aviso.textContent = `${plural(falta, 'não existe', 'não existem')} no banco e não ${falta === 1 ? 'será substituída' : 'serão substituídas'} por outra matéria.`;
        resumo.appendChild(aviso);
    }
}

function avisarErro(mensagem) {
    const resumo = $('resumo-geracao');
    resumo.className = 'resumo resumo-erro';
    resumo.textContent = mensagem;
}

/* Geração */
function montarPedido() {
    const base = {
        formato: estado.formato,
        banca_estilo: estado.formato,
        incluir_autorais: estado.incluirAutorais,
    };
    if (estado.modo === 'edital') {
        const igualProva = Object.keys(estado.pesos).every((m) => estado.pesos[m] === estado.quantidades[m]);
        const total = Object.values(estado.quantidades).reduce((soma, n) => soma + (n || 0), 0);
        return {
            ...base,
            modo: 'edital',
            concurso: estado.concurso,
            cargo: estado.cargo,
            quantidade: total,
            quantidades: igualProva ? null : estado.quantidades,
        };
    }
    return {
        ...base,
        modo: 'materia',
        materia: estado.materia,
        concurso: estado.filtroConcurso,
        cargo: estado.filtroCargo,
        quantidade: estado.qtdTreino,
    };
}

function pedidoValido() {
    if (estado.modo === 'edital') {
        return estado.cargo && Object.values(estado.quantidades).some((n) => n > 0);
    }
    return estado.materia && estado.qtdTreino > 0;
}

async function gerar() {
    if (estado.gerando) return;
    if (!pedidoValido()) {
        atualizarResumo();
        return;
    }
    const botao = $('btn-gerar');
    estado.gerando = true;
    botao.disabled = true;
    botao.textContent = 'Gerando PDF...';
    try {
        const dados = await api('/api/v2/simulado/gerar', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(montarPedido()),
        });
        mostrarResultado(dados);
        carregarRecentes();
        carregarBanco();
        atualizarResumo();
    } catch (erro) {
        avisarErro(`O PDF não foi gerado: ${erro.message}`);
    } finally {
        estado.gerando = false;
        botao.disabled = false;
        botao.textContent = 'Gerar PDF';
    }
}

function mostrarResultado(dados) {
    $('resultado').hidden = false;
    $('resultado-arquivo').textContent = dados.arquivo;
    let detalhe = `${plural(dados.questoes_geradas, 'questão', 'questões')}, gabarito no final.`;
    if (dados.autorais_usadas) detalhe += ` ${plural(dados.autorais_usadas, 'autoral', 'autorais')}.`;
    $('resultado-detalhe').textContent = detalhe;
    $('btn-abrir-pdf').onclick = () => window.open(`${dados.url_download}?inline=true`, '_blank');
    $('btn-baixar-pdf').href = dados.url_download;
    $('btn-baixar-pdf').setAttribute('download', dados.arquivo);

    const lacunas = Object.entries(dados.lacunas || {});
    $('lacunas-alert').hidden = lacunas.length === 0;
    if (lacunas.length) {
        const total = lacunas.reduce((soma, [, n]) => soma + n, 0);
        $('lacunas-msg').textContent = `${plural(total, 'questão ficou', 'questões ficaram')} de fora por falta no banco:`;
        const lista = $('lacunas-list');
        lista.replaceChildren();
        lacunas.forEach(([materia, n]) => {
            const item = document.createElement('li');
            item.textContent = `${materia}: ${numero(n)}`;
            lista.appendChild(item);
        });
    }
    if (window.innerWidth <= 1000) $('resultado').scrollIntoView({ block: 'nearest' });
}

/* Simulados gerados */
function dataLegivel(segundos) {
    const data = new Date(segundos * 1000);
    const hora = data.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
    if (data.toDateString() === new Date().toDateString()) return `hoje às ${hora}`;
    return `${data.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' })} às ${hora}`;
}

async function carregarRecentes() {
    const lista = $('lista-simulados-recentes');
    try {
        const itens = await api('/api/simulados/recentes');
        lista.replaceChildren();
        if (!itens.length) {
            const vazio = document.createElement('p');
            vazio.className = 'vazio';
            vazio.textContent = 'Os PDFs que você gerar aparecem aqui.';
            lista.appendChild(vazio);
            return;
        }
        const visiveis = estado.verTodosRecentes ? itens : itens.slice(0, RECENTES_VISIVEIS);
        visiveis.forEach((item) => lista.appendChild(itemRecente(item)));
        if (itens.length > RECENTES_VISIVEIS) {
            const alternar = document.createElement('button');
            alternar.type = 'button';
            alternar.className = 'botao-texto ver-todos';
            alternar.textContent = estado.verTodosRecentes ? 'Mostrar menos' : `Mostrar todos (${itens.length})`;
            alternar.addEventListener('click', () => {
                estado.verTodosRecentes = !estado.verTodosRecentes;
                carregarRecentes();
            });
            lista.appendChild(alternar);
        }
    } catch (erro) {
        const falha = document.createElement('p');
        falha.className = 'vazio';
        falha.textContent = `Não foi possível listar os PDFs: ${erro.message}`;
        lista.replaceChildren(falha);
    }
}

function itemRecente(item) {
    const url = `/api/simulados/download/${encodeURIComponent(item.nome)}`;
    const bloco = document.createElement('div');
    bloco.className = 'recente';

    const nome = document.createElement('p');
    nome.className = 'arquivo';
    nome.textContent = item.nome;
    const meta = document.createElement('p');
    meta.className = 'detalhe';
    meta.textContent = `Gerado ${dataLegivel(item.data)}, ${numero(Math.round(item.tamanho_kb))} KB`;

    const acoes = document.createElement('div');
    acoes.className = 'recente-acoes';
    const abrir = document.createElement('a');
    abrir.href = `${url}?inline=true`;
    abrir.target = '_blank';
    abrir.rel = 'noopener';
    abrir.textContent = 'Abrir';
    const baixar = document.createElement('a');
    baixar.href = url;
    baixar.setAttribute('download', item.nome);
    baixar.textContent = 'Baixar';
    const excluir = document.createElement('button');
    excluir.type = 'button';
    excluir.className = 'excluir';
    excluir.textContent = 'Excluir';
    excluir.addEventListener('click', () => excluirSimulado(item.nome));
    acoes.append(abrir, baixar, excluir);

    bloco.append(nome, meta, acoes);
    return bloco;
}

async function excluirSimulado(nome) {
    if (!await confirmar(`Excluir o arquivo ${nome}? As questões dele continuam no banco.`, 'Excluir')) return;
    try {
        await api(`/api/simulados/${encodeURIComponent(nome)}`, { method: 'DELETE' });
        if ($('resultado-arquivo').textContent === nome) $('resultado').hidden = true;
    } catch (erro) {
        avisarErro(`Não foi possível excluir: ${erro.message}`);
    }
    carregarRecentes();
}

/* Banco: total e questões usadas */
async function carregarBanco() {
    try {
        estado.statsBanco = await api('/api/stats');
        const materias = Object.values(estado.statsBanco);
        const total = materias.reduce((soma, m) => soma + m.total, 0);
        const usadas = materias.reduce((soma, m) => soma + (m.usadas || 0), 0);
        $('total-banco').textContent = `${plural(total, 'questão', 'questões')} no banco`;
        $('usadas-bloco').hidden = usadas === 0;
        $('usadas-detalhe').textContent = `${plural(usadas, 'questão já saiu', 'questões já saíram')} em simulados e só ${usadas === 1 ? 'volta' : 'voltam'} quando as inéditas acabam. Libere para sortear todas por igual.`;
        atualizarDisponivelTreino();
    } catch (erro) {
        console.error('Erro ao carregar o banco:', erro);
    }
}

async function carregarAutorais() {
    try {
        estado.autorais = await api('/api/autorais/resumo');
        if (estado.autorais.total) {
            $('autorais-detalhe').textContent = `${numero(estado.autorais.total)} questões escritas a partir do edital da DPDF. Não são de prova: só entram onde faltar questão real e vêm identificadas no PDF, com justificativa.`;
        }
    } catch (erro) {
        console.error('Erro ao carregar autorais:', erro);
    }
}

async function liberarUsadas() {
    if (!await confirmar('Liberar todas as questões já usadas? Elas voltam a ser sorteadas como inéditas. Isso não pode ser desfeito.', 'Liberar')) return;
    try {
        await api('/api/simulados/zerar', { method: 'POST' });
        carregarBanco();
    } catch (erro) {
        avisarErro(`Não foi possível liberar: ${erro.message}`);
    }
}

/* Confirmação */
function confirmar(texto, rotulo) {
    const dialogo = $('confirmacao');
    $('confirmacao-texto').textContent = texto;
    $('confirmacao-sim').textContent = rotulo;
    dialogo.showModal();
    return new Promise((resolver) => {
        const fechar = (resposta) => {
            dialogo.close();
            $('confirmacao-sim').onclick = null;
            $('confirmacao-nao').onclick = null;
            dialogo.oncancel = null;
            resolver(resposta);
        };
        $('confirmacao-sim').onclick = () => fechar(true);
        $('confirmacao-nao').onclick = () => fechar(false);
        dialogo.oncancel = (e) => {
            e.preventDefault();
            fechar(false);
        };
    });
}
