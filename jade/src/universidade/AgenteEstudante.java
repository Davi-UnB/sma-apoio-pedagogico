package universidade;

import jade.core.AID;
import jade.core.Agent;
import jade.core.behaviours.CyclicBehaviour;
import jade.core.behaviours.OneShotBehaviour;
import jade.lang.acl.ACLMessage;
import jade.lang.acl.MessageTemplate;

import java.util.Scanner;

/**
 * Representa o estudante no ecossistema.
 * Lê as mensagens do estudante no terminal, encaminha ao agente de ensino
 * e mostra as respostas.
 */
public class AgenteEstudante extends Agent {

    private int contadorConversas = 0;

    @Override
    protected void setup() {
        System.out.println("[AgenteEstudante] Pronto: " + getAID().getName());

        // Behaviour que mostra as respostas que chegam
        addBehaviour(new ReceberRespostas());

        // O terminal é lido em uma thread separada, porque nextLine() fica esperando
        // o usuário digitar, e isso travaria a thread do agente (seção 4.2.1).
        Thread console = new Thread(this::lerTerminal, "terminal-estudante");
        console.setDaemon(true);
        console.start();
    }

    @Override
    protected void takeDown() {
        System.out.println("[AgenteEstudante] Encerrando.");
    }

    /**
     * Roda na thread do terminal, NÃO na thread do agente.
     * Por isso ela só adiciona behaviours: o trabalho é feito depois, pela thread do agente.
     */
    private void lerTerminal() {
        try {
            Thread.sleep(1500);   // espera os logs de inicialização do JADE
        } catch (InterruptedException e) {
            return;
        }
        Scanner scanner = new Scanner(System.in);
        System.out.println();
        System.out.println("Digite sua mensagem para o Agente Estudante (ou 'sair' para encerrar):");
        while (scanner.hasNextLine()) {
            String texto = scanner.nextLine().trim();
            if (texto.isEmpty()) {
                continue;
            }
            if (texto.equalsIgnoreCase("sair")) {
                doDelete();
                return;
            }
            addBehaviour(new EncaminharAoEnsino(texto));
        }
    }

    /** Envia a mensagem do estudante ao agente de ensino. Roda uma vez. */
    private class EncaminharAoEnsino extends OneShotBehaviour {
        private final String texto;

        EncaminharAoEnsino(String texto) {
            super(AgenteEstudante.this);
            this.texto = texto;
        }

        @Override
        public void action() {
            System.out.println("[Estudante -> AgenteEstudante] " + texto);

            AID ensino = PaginasAmarelas.buscar(myAgent, PaginasAmarelas.SERVICO_ENSINO);
            if (ensino == null) {
                System.out.println("[AgenteEstudante] Nenhum agente de ensino disponível no momento.");
                return;
            }

            ACLMessage pedido = new ACLMessage(ACLMessage.REQUEST);
            pedido.addReceiver(ensino);
            pedido.setContent(texto);
            pedido.setConversationId("estudo-" + (++contadorConversas));
            System.out.println("[AgenteEstudante -> " + ensino.getLocalName() + "] REQUEST enviado.");
            myAgent.send(pedido);
        }
    }

    /** Mostra as respostas do agente de ensino. Roda até o agente morrer. */
    private class ReceberRespostas extends CyclicBehaviour {
        private final MessageTemplate modelo = MessageTemplate.or(
                MessageTemplate.MatchPerformative(ACLMessage.INFORM),
                MessageTemplate.MatchPerformative(ACLMessage.FAILURE));

        ReceberRespostas() {
            super(AgenteEstudante.this);
        }

        @Override
        public void action() {
            ACLMessage resposta = myAgent.receive(modelo);
            if (resposta != null) {
                String tipo = ACLMessage.getPerformative(resposta.getPerformative());
                System.out.println("[" + resposta.getSender().getLocalName() + " -> AgenteEstudante] "
                        + tipo + ": " + resposta.getContent());
                System.out.println("[AgenteEstudante -> Estudante] " + resposta.getContent());
                System.out.println();
            } else {
                block();
            }
        }
    }
}
