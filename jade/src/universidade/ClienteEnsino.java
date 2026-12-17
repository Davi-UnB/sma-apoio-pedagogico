package universidade;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URI;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/**
 * Cliente HTTP (Java 8) para o serviço Python de ensino/geração (LLM).
 * Envia POST /responder com a pergunta do estudante e os trechos recuperados pelo Curador.
 */
public class ClienteEnsino {

    private static final int TIMEOUT_CONEXAO_MS = 5000;
    private static final int TIMEOUT_LEITURA_MS = 95000;

    private final String urlBase;

    public ClienteEnsino() {
        String urlEnv = System.getenv("ENSINO_API_URL");
        this.urlBase = (urlEnv != null && !urlEnv.trim().isEmpty())
                ? urlEnv.trim().replaceAll("/+$", "")
                : "http://127.0.0.1:8001";
    }

    /**
     * Chama POST /responder e devolve a orientação pedagógica gerada pelo LLM.
     */
    public String responder(String pergunta, String contexto) throws IOException {
        URL url = URI.create(urlBase + "/responder").toURL();
        HttpURLConnection conn = (HttpURLConnection) url.openConnection();
        try {
            conn.setRequestMethod("POST");
            conn.setConnectTimeout(TIMEOUT_CONEXAO_MS);
            conn.setReadTimeout(TIMEOUT_LEITURA_MS);
            conn.setDoOutput(true);
            conn.setRequestProperty("Content-Type", "application/json; charset=UTF-8");
            conn.setRequestProperty("Accept", "text/plain; charset=UTF-8");

            String corpoJson = "{\"pergunta\":\"" + escaparJson(pergunta)
                    + "\",\"contexto\":\"" + escaparJson(contexto) + "\"}";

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
                throw new IOException("Serviço de ensino respondeu HTTP " + status + ": " + resposta);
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
        if (texto == null) {
            return "";
        }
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
