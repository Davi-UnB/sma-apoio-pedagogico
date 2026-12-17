package universidade;

import jade.core.AID;
import jade.core.Agent;
import jade.domain.DFService;
import jade.domain.FIPAAgentManagement.DFAgentDescription;
import jade.domain.FIPAAgentManagement.ServiceDescription;
import jade.domain.FIPAException;

public final class PaginasAmarelas {
    public static final String SERVICO_ENSINO = "ensino";
    public static final String SERVICO_CURADORIA = "curadoria";

    private PaginasAmarelas() {}

    public static void registrar(Agent agente, String tipo){
        DFAgentDescription dfd = new DFAgentDescription();
        dfd.setName(agente.getAID());
        ServiceDescription sd = new ServiceDescription();
        sd.setType(tipo);
        sd.setName(agente.getLocalName() + "-" + tipo);
        dfd.addServices(sd);
        try {
            DFService.register(agente, dfd);
        } catch (FIPAException e){
            e.printStackTrace();
        }
    }

    public static void desregistrar(Agent agente){
        try{
            DFService.deregister(agente);
        } catch (FIPAException e) {
            e.printStackTrace();
        }
    }

    public static AID buscar(Agent agente, String tipo){
        DFAgentDescription modelo = new DFAgentDescription();
        ServiceDescription sd = new ServiceDescription();
        sd.setType(tipo);
        modelo.addServices(sd);
        try {
            DFAgentDescription[] resultado = DFService.search(agente, modelo);
            if (resultado.length > 0) {
                return resultado[0].getName();
            }
        } catch (FIPAException e) {
            e.printStackTrace();
        }
        return null;
    }
}