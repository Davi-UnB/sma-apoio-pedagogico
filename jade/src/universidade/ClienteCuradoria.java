package universidade;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/**
 * Cliente HTTP (Java 8) para o serviço Python de curadoria (ADR 0002).
 * Usa HttpURLConnection (nativo do Java 8) para enviar POST /busca.
 */
public class ClienteCuradoria {

    private static final int TIMEOUT_CONEXAO_MS = 5000;
    private static final int TIMEOUT_LEITURA_MS = 30000;

    private final String urlBase;
    private final int topK;
    private final String modo;

    public ClienteCuradoria() {
        String urlEnv = System.getenv("CURADORIA_API_URL");
        this.urlBase = (urlEnv != null && !urlEnv.trim().isEmpty())
                ? urlEnv.trim().replaceAll("/+$", "")
                : "http://127.0.0.1:8000";

        String kEnv = System.getenv("CURADORIA_TOP_K");
        this.topK = (kEnv != null && !kEnv.trim().isEmpty()) ? Integer.parseInt(kEnv.trim()) : 3;

        String modoEnv = System.getenv("CURADORIA_MODO");
        this.modo = (modoEnv != null && !modoEnv.trim().isEmpty()) ? modoEnv.trim() : "densa";
    }

    /**
     * Consulta POST /busca e devolve os trechos recuperados com suas fontes.
     */
    public String buscar(String pergunta) throws IOException {
        URL url = new URL(urlBase + "/busca");
        HttpURLConnection conn = (HttpURLConnection) url.openConnection();
        try {
            conn.setRequestMethod("POST");
            conn.setConnectTimeout(TIMEOUT_CONEXAO_MS);
            conn.setReadTimeout(TIMEOUT_LEITURA_MS);
            conn.setDoOutput(true);
            conn.setRequestProperty("Content-Type", "application/json; charset=UTF-8");
            conn.setRequestProperty("Accept", "text/plain; charset=UTF-8");

            String corpoJson = "{\"pergunta\":\"" + escaparJson(pergunta)
                    + "\",\"k\":" + topK
                    + ",\"modo\":\"" + escaparJson(modo) + "\"}";

            byte[] bytes = corpoJson.getBytes(StandardCharsets.UTF_8);
            try (OutputStream out = conn.getOutputStream()) {
                out.write(bytes);
            }

            int status = conn.getResponseCode();
            InputStream stream = (status >= 200 && status < 300)
                    ? conn.getInputStream()
                    : conn.getErrorStream();
            String resposta = lerTudo(stream);

            if (status < 200 || status >= 300) {
                throw new IOException("Serviço de curadoria respondeu HTTP " + status + ": " + resposta);
            }
            return resposta;
        } finally {
            conn.disconnect();
        }
    }

    private static String lerTudo(InputStream stream) throws IOException {
        if (stream == null) {
            return "";
        }
        StringBuilder sb = new StringBuilder();
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(stream, StandardCharsets.UTF_8))) {
            String linha;
            boolean primeira = true;
            while ((linha = reader.readLine()) != null) {
                if (!primeira) {
                    sb.append('\n');
                }
                sb.append(linha);
                primeira = false;
            }
        }
        return sb.toString();
    }

    private static String escaparJson(String texto) {
        StringBuilder sb = new StringBuilder(texto.length());
        for (int i = 0; i < texto.length(); i++) {
            char c = texto.charAt(i);
            switch (c) {
                case '\\': sb.append("\\\\"); break;
                case '"':  sb.append("\\\""); break;
                case '\n': sb.append("\\n");  break;
                case '\r': sb.append("\\r");  break;
                case '\t': sb.append("\\t");  break;
                default:
                    if (c < 0x20) {
                        sb.append(String.format("\\u%04x", (int) c));
                    } else {
                        sb.append(c);
                    }
            }
        }
        return sb.toString();
    }
}
