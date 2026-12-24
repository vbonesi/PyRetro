package com.pyretro.app
import org.junit.Assert.*
import org.junit.Test
import java.io.File
import java.nio.file.Files

/** A0: as falhas de cada aparelho vão para a nuvem e aparecem nos outros (mesmo formato de core/falhas.py). */
class CloudFalhasTest {
    private val pasta=Files.createTempDirectory("falhas").toFile()
    private val marca=File(pasta,"marca");private val copia=File(pasta,"copia")
    private fun celular(vararg falhas:String)=FalhasDe("Celular X",falhas.toList())

    @Test fun publicaSoQuandoMudaENadaSemFalha() {
        val nuvem=MemoryCloudStorage()
        assertFalse(CloudFalhas.publicar(nuvem,"android-1",celular(),marca));assertTrue(nuvem.files.isEmpty())
        assertTrue(CloudFalhas.publicar(nuvem,"android-1",celular("a"),marca))
        assertFalse(CloudFalhas.publicar(nuvem,"android-1",celular("a"),marca))
        assertTrue(CloudFalhas.publicar(nuvem,"android-1",celular("b","a"),marca))
        assertEquals(celular("b","a"),CloudFalhas.ler(String(nuvem.get("falhas/android-1.json"))))
    }
    @Test fun buscaAsDosOutrosEIgnoraOQueNaoEntende() {
        val nuvem=MemoryCloudStorage()
        assertFalse(CloudFalhas.buscar(nuvem,"android-1",copia));assertTrue(CloudFalhas.guardadas(copia).isEmpty())
        // Como o PC escreve (json.dumps).
        nuvem.put("falhas/pc.json","""{"versao": 1, "nome": "PC", "falhas": ["2026-12-24 10:00:00 · tarefa: sem espaço"]}""".toByteArray())
        nuvem.put("falhas/android-1.json","""{"versao":1,"nome":"eu","falhas":["x"]}""".toByteArray())
        nuvem.put("falhas/novo.json","""{"versao":2,"nome":"Novo","falhas":["x"]}""".toByteArray())
        nuvem.put("falhas/quebrado.json","{".toByteArray())
        assertTrue(CloudFalhas.buscar(nuvem,"android-1",copia));assertFalse(CloudFalhas.buscar(nuvem,"android-1",copia))
        assertEquals(listOf(FalhasDe("PC",listOf("2026-12-24 10:00:00 · tarefa: sem espaço"))),CloudFalhas.guardadas(copia))
    }
    @Test fun situacaoTemUmaSecaoPorAparelho() {
        assertTrue(SituationRules.falhasOutros(StatusInfo()).isEmpty())
        assertEquals(listOf("Falhas registradas · PC" to "1 mais recente:\na"),SituationRules.falhasOutros(StatusInfo(falhasOutros=listOf(FalhasDe("PC",listOf("a"))))))
    }
}
