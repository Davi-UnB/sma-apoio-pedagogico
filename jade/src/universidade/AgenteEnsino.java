package universidade;

import jade.core.AID;
import jade.core.Agent;
import jade.core.behaviours.Behaviour;
import jade.core.behaviours.CyclicBehaviour;
import jade.lang.acl.ACLMessage;
import jade.lang.acl.MessageTemplate;

import java.io.IOException;

/**
 * Agente de ensino: recebe a pergunta do agente estudante, consulta o curador
 * para obter os trechos factuais e chama o serviço de ensino (LLM + prompt pedagógico)
 * para gerar a orientação com fontes citadas.
 */
public class AgenteEnsino extends Agent {

    private int contadorConsultas = 0;
    private ClienteEnsino clienteEnsino;

    @Override
    protected void setup() {
        clienteEnsino = new ClienteEnsino();
        PaginasAmarelas.registrar(this, PaginasAmarelas.SERVICO_ENSINO);
        addBehaviour(new AtenderEstudantes());
        System.out.println("[AgenteEnsino] Pronto e registrado no DF como '"
                + PaginasAmarelas.SERVICO_ENSINO + "'.");
    }

    @Override
    protected void takeDown() {
        PaginasAmarelas.desregistrar(this);
        System.out.println("[AgenteEnsino] Encerrando.");
    }

    /**
     * Servidor: espera pedidos (REQUEST) e, para cada um, cria uma consulta ao curador.
     * Só aceita REQUEST, para não "roubar" as respostas do curador (INFORM),
     * que são tratadas pelo behaviour ConsultarCurador.
     */
    private class AtenderEstudantes extends CyclicBehaviour {
        private final MessageTemplate modelo = MessageTemplate.MatchPerformative(ACLMessage.REQUEST);

        AtenderEstudantes() {
            super(AgenteEnsino.this);
        }

        @Override
        public void action() {
            ACLMessage pedido = myAgent.receive(modelo);
            if (pedido != null) {
                System.out.println("[" + pedido.getSender().getLocalName() + " -> AgenteEnsino] REQUEST: "
                        + pedido.getContent());
                myAgent.addBehaviour(new ConsultarCurador(pedido));
            } else {
                block();
            }
        }
    }

    /**
     * Behaviour genérico em dois passos (máquina de estados):
     *   passo 0: envia o REQUEST ao curador;
     *   passo 1: espera a resposta do curador e responde ao agente estudante.
     * Cada consulta tem o seu próprio objeto, então várias podem acontecer ao mesmo tempo.
     */
    private class ConsultarCurador extends Behaviour {
        private final ACLMessage pedidoDoEstudante;
        private MessageTemplate modeloResposta;
        private int passo = 0;

        ConsultarCurador(ACLMessage pedidoDoEstudante) {
            super(AgenteEnsino.this);
            this.pedidoDoEstudante = pedidoDoEstudante;
        }

        @Override
        public void action() {
            switch (passo) {
                case 0: {
                    AID curador = PaginasAmarelas.buscar(myAgent, PaginasAmarelas.SERVICO_CURADORIA);
                    if (curador == null) {
                        responderAoEstudante(ACLMessage.FAILURE,
                                "Nenhum agente curador disponível no momento.");
                        passo = 2;
                        return;
                    }

                    String idConsulta = "consulta-" + (++contadorConsultas);
                    ACLMessage consulta = new ACLMessage(ACLMessage.REQUEST);
                    consulta.addReceiver(curador);
                    consulta.setContent(pedidoDoEstudante.getContent());
                    consulta.setConversationId(pedidoDoEstudante.getConversationId());
                    consulta.setReplyWith(idConsulta);   // o curador vai citar isso em in-reply-to
                    System.out.println("[AgenteEnsino -> " + curador.getLocalName() + "] REQUEST enviado.");
                    myAgent.send(consulta);

                    // Só aceita a resposta DESTA consulta
                    modeloResposta = MessageTemplate.MatchInReplyTo(idConsulta);
                    passo = 1;
                    break;
                }
                case 1: {
                    ACLMessage resposta = myAgent.receive(modeloResposta);
                    if (resposta == null) {
                        block();   // dorme até chegar uma mensagem nova
                        return;
                    }
                    System.out.println("[" + resposta.getSender().getLocalName() + " -> AgenteEnsino] "
                            + ACLMessage.getPerformative(resposta.getPerformative()) + ": "
                            + resposta.getContent());

                    if (resposta.getPerformative() == ACLMessage.INFORM) {
                        try {
                            String orientacao = clienteEnsino.responder(
                                    pedidoDoEstudante.getContent(), resposta.getContent());
                            responderAoEstudante(ACLMessage.INFORM, orientacao);
                        } catch (IOException e) {
                            responderAoEstudante(ACLMessage.FAILURE,
                                    "Falha ao gerar resposta pedagógica (LLM): " + e.getMessage());
                        }
                    } else {
                        responderAoEstudante(ACLMessage.FAILURE,
                                "Não consegui obter o conteúdo com o curador.");
                    }
                    passo = 2;
                    break;
                }
            }
        }

        @Override
        public boolean done() {
            return passo == 2;
        }

        private void responderAoEstudante(int performativa, String conteudo) {
            ACLMessage resposta = pedidoDoEstudante.createReply();
            resposta.setPerformative(performativa);
            resposta.setContent(conteudo);
            System.out.println("[AgenteEnsino -> " + pedidoDoEstudante.getSender().getLocalName() + "] "
                    + ACLMessage.getPerformative(performativa) + " enviado.");
            myAgent.send(resposta);
        }
    }
}
