package sma;

import jade.core.Agent;
import jade.core.behaviours.CyclicBehaviour;
import jade.lang.acl.ACLMessage;
import jade.lang.acl.MessageTemplate;

/**
 * Agente curador: responde às consultas com o conteúdo do material.
 * Ainda sem "cérebro": não usa RAG nem base vetorial, sempre devolve o mesmo trecho.
 */
public class AgenteCurador extends Agent {

    @Override
    protected void setup() {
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

                // Aqui, no futuro, entra a busca semântica na base vetorial (RAG).
                ACLMessage resposta = consulta.createReply();   // preenche in-reply-to e conversation-id
                resposta.setPerformative(ACLMessage.INFORM);
                resposta.setContent("Pi é aproximadamente 3,14159. (Fonte: material de exemplo)");
                System.out.println("[AgenteCurador -> " + consulta.getSender().getLocalName()
                        + "] INFORM enviado.");
                myAgent.send(resposta);
            } else {
                block();
            }
        }
    }
}
