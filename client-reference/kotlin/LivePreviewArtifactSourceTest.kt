package com.pico.contest.objectionxr.diorama.host

import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test
import java.io.File
import java.nio.file.Files

class LivePreviewArtifactSourceTest {

    @Test
    fun `resolvePreviewFile rejects traversal`() {
        val root = Files.createTempDirectory("live_preview_test").toFile()
        try {
            val bundleDir = File(root, "fruit_tv_portal").also { it.mkdirs() }
            val safe = File(bundleDir, "models/room.glb")
            safe.parentFile?.mkdirs()
            safe.writeText("stub")

            assertNotNull(
                LivePreviewArtifactSource.resolvePreviewFile(root, "fruit_tv_portal", "models/room.glb"),
            )
            assertNull(
                LivePreviewArtifactSource.resolvePreviewFile(root, "fruit_tv_portal", "../outside.glb"),
            )
            assertNull(
                LivePreviewArtifactSource.resolvePreviewFile(root, "../evil", "models/room.glb"),
            )
        } finally {
            root.deleteRecursively()
        }
    }
}