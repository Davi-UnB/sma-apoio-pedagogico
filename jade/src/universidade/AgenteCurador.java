package universidade;

import jade.core.Agent;
import jade.core.behaviours.CyclicBehaviour;
import jade.lang.acl.ACLMessage;
import jade.lang.acl.MessageTemplate;

import java.io.IOException;

/**
 * Agente curador: responde às consultas consultando o serviço HTTP de curadoria (RAG).
 */
public class AgenteCurador extends Agent {

    private ClienteCuradoria clienteCuradoria;

    @Override
    protected void setup() {
        clienteCuradoria = new ClienteCuradoria();
        PaginasAmarelas.registrar(this, PaginasAmarelas.SERVICO_CURADORIA);
        addBehaviour(new AtenderConsultas());
        System.out.println("[AgenteCurador] Pronto e registrado no DF como '"
                + PaginasAmarelas.SERVICO_CURADORIA + "'.");
    }

    @Override
    protected void takeDown() {
        PaginasAmarelas.desregistrar(this);
        System.out.println("[AgenteCurador] Encerrando.");
    }

    /** Servidor: para cada REQUEST, responde com INFORM. */
    private class AtenderConsultas extends CyclicBehaviour {
        private final MessageTemplate modelo = MessageTemplate.MatchPerformative(ACLMessage.REQUEST);

        AtenderConsultas() {
            super(AgenteCurador.this);
        }

        @Override
        public void action() {
            ACLMessage consulta = myAgent.receive(modelo);
            if (consulta != null) {
                System.out.println("[" + consulta.getSender().getLocalName() + " -> AgenteCurador] REQUEST: "
                        + consulta.getContent());

                ACLMessage resposta = consulta.createReply();   // preenche in-reply-to e conversation-id
                try {
                    String trechos = clienteCuradoria.buscar(consulta.getContent());
                    resposta.setPerformative(ACLMessage.INFORM);
                    resposta.setContent(trechos);
                    System.out.println("[AgenteCurador -> " + consulta.getSender().getLocalName()
                            + "] INFORM enviado.");
                } catch (IOException e) {
                    resposta.setPerformative(ACLMessage.FAILURE);
                    resposta.setContent("Falha ao consultar o serviço de curadoria: " + e.getMessage());
                    System.out.println("[AgenteCurador -> " + consulta.getSender().getLocalName()
                            + "] FAILURE enviado: " + e.getMessage());
                }
                myAgent.send(resposta);
            } else {
                block();
            }
        }
    }
}
