package com.pyretro.app
import org.junit.Assert.*
import org.junit.Test
import java.nio.file.Files

class CloudLogosTest {
    private class Falso(val arquivos:Map<String,ByteArray>):CloudStorage {
        override fun list(prefix:String)=arquivos.filterKeys { it.startsWith(prefix) }.map { CloudEntry(it.key,it.value.size.toLong()) }
        override fun exists(path:String)=path in arquivos
        override fun get(path:String)=arquivos[path] ?: throw CloudNotFound(path)
        override fun put(path:String,data:ByteArray,overwrite:Boolean)=throw UnsupportedOperationException()
        override fun trash(path:String)=throw UnsupportedOperationException()
    }
    private val png=byteArrayOf(0x89.toByte(),0x50,0x4E,0x47,0x0D,0x0A,0x1A,0x0A,1,2,3)

    @Test fun comAPastaBaixaSemElaVoltaASilhueta() {
        val cache=Files.createTempDirectory("logos").toFile()
        val r=CloudLogos.sincronizar(Falso(mapOf("logos/switch.png" to png,"logos/ps4.png" to "<svg/>".toByteArray(),
            "logos/../fora.png" to png,"logos/Steam.png" to png)),cache)
        assertEquals(listOf("switch") to listOf("ps4"),r.baixados to r.recusados)
        assertEquals(setOf("switch"),CloudLogos.disponiveis(cache))
        assertNotNull(CloudLogos.arquivo(cache,"switch"));assertNull(CloudLogos.arquivo(cache,"../switch"))
        val r2=CloudLogos.sincronizar(Falso(emptyMap()),cache)
        assertEquals(listOf("switch"),r2.removidos);assertTrue(CloudLogos.disponiveis(cache).isEmpty())
    }
}
