# Privacidade na demonstração

O painel inicia com dados fictícios. O modo de demonstração roda no navegador,
sem autenticação, coleta ou inferência. As pontuações simuladas servem apenas
para testar a interface. Para executar a API real, configure temporariamente
VITE_USAR_MOCK=false no ambiente do Vite e reinicie o servidor.


Com as dependências instaladas, execute `python src/api.py` em `back` e
`npm run dev` em `front`. Use o endereço local do Vite na porta 5173.
Na tela de entrada, cole somente a chave do terminal da API. A chave muda
quando a API reinicia. Não divulgue o terminal nem use a senha do X nessa tela.
Após cinco erros, o login local fica bloqueado por 60 segundos, inclusive com
a chave correta. Execute uma única instância da API e mantenha o Vite local.

O monitor aceita uma sessão por vez. Entrar novamente invalida a anterior.
O token fica na memória da aba. Sair ou ficar 30 minutos sem interagir com
o monitor remove os resultados da memória da API e solicita o cancelamento
da coleta. O processamento em andamento pode levar algum tempo para parar.
Consultas automáticas, leitura passiva e ações em outra janela não renovam
o acesso. Arquivos já exportados continuam em disco. Se a API estiver
inacessível ao sair, o servidor só revogará a sessão por inatividade,
reinício ou novo login. A demonstração com dados fictícios dispensa login.

## Conta do X

Use uma conta exclusiva da pesquisa com autenticação em duas etapas.
Entre diretamente em x.com na janela dedicada. O perfil fica em
`~/.monitor-x/perfil`. Feche instâncias antigas com depuração remota.
O monitor não aceita CDP nem diretórios de perfil personalizados.
Se usou outra pasta anteriormente, a limpeza não alcança essa pasta.

**Sair do monitor** mantém o login do X. Para remover os cookies antes de sair,
finalize a busca e escolha **Apagar cookies do X**. Confirme e aguarde a mensagem.
Isso limpa os cookies de todo o perfil dedicado, sem apagar histórico ou
armazenamento local e sem revogar sessões remotas nas configurações do X.

## Pesquisa

As saídas locais omitem links de origem e IDs dos posts e ocultam padrões comuns
de contato. Trechos de texto podem identificar pessoas. Revise manualmente antes
de compartilhar e prefira divulgar métricas agregadas. Não publique os CSVs.
O ignore não remove dados do histórico nem protege arquivos já rastreados.

Depois da preparação, a primeira execução de `treinar_bertimbau.py` cria
`revisao_teste.csv` na pasta dos dados preparados e pausa. Preencha a coluna
`categoria` usando as classes informadas, sem consultar previsões. Mantenha
o texto, a ordem, o separador vírgula e a codificação UTF-8. Rode o treino
novamente. Se mudar a amostra, arquive a revisão anterior em local privado
e faça nova anotação. Treino e validação usam rótulos automáticos. O teste
mede a concordância com a revisão na amostra filtrada, não em todo o X.
Verifique também paráfrases, nomes e duplicatas semânticas manualmente.

Execute `python src/test_seguranca.py` em `back` para testar com dados fictícios.
