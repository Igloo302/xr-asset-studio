package com.pico.contest.objectionxr.diorama.host

import android.content.Context
import com.pico.contest.objectionxr.diorama.api.ArtifactSource
import com.pico.contest.objectionxr.diorama.api.ArtifactStorageOrigin
import com.pico.contest.objectionxr.diorama.api.ResolvedBundleAsset
import com.pico.contest.objectionxr.diorama.api.sanitizeBundleId
import com.pico.contest.objectionxr.diorama.api.sanitizeBundleRelativePath
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File

/**
 * Debug live-preview bundle source rooted at `files/live_preview/<bundleId>/`.
 * Missing files fall back to [fallback] (typically [AssetArtifactSource]).
 */
class LivePreviewArtifactSource(
    private val context: Context,
    private val fallback: ArtifactSource,
) : ArtifactSource {

    override val sourceId: String = "live_preview"

    private val previewRoot: File?
        get() = context.getExternalFilesDir(null)?.let { File(it, LIVE_PREVIEW_DIR) }

    override suspend fun listBundleIds(): List<String> = withContext(Dispatchers.IO) {
        val root = previewRoot ?: return@withContext emptyList()
        if (!root.isDirectory) return@withContext emptyList()
        root.listFiles()
            .orEmpty()
            .mapNotNull { entry ->
                if (!entry.isDirectory) return@mapNotNull null
                val id = sanitizeBundleId(entry.name) ?: return@mapNotNull null
                if (File(entry, AssetArtifactSource.MANIFEST_FILE).isFile) id else null
            }
            .sorted()
    }

    override suspend fun readManifestJson(bundleId: String): String? = withContext(Dispatchers.IO) {
        readPreviewManifestOrNull(bundleId) ?: fallback.readManifestJson(bundleId)
    }

    override fun resolveAsset(bundleId: String, relativePath: String): ResolvedBundleAsset? {
        resolvePreviewFile(bundleId, relativePath)?.let { file ->
            val safeRelative = sanitizeBundleRelativePath(relativePath) ?: return@let null
            val abs = file.absolutePath
            return ResolvedBundleAsset(
                relativePath = safeRelative,
                origin = ArtifactStorageOrigin.LOCAL_FILE,
                entityUri = "file://$abs",
                sdkResourcePath = abs,
            )
        }
        return fallback.resolveAsset(bundleId, relativePath)
    }

    override fun localFileFor(bundleId: String, relativePath: String): ResolvedBundleAsset? {
        resolvePreviewFile(bundleId, relativePath)?.let { file ->
            val safeRelative = sanitizeBundleRelativePath(relativePath) ?: return@let null
            val abs = file.absolutePath
            return ResolvedBundleAsset(
                relativePath = safeRelative,
                origin = ArtifactStorageOrigin.LOCAL_FILE,
                entityUri = "file://$abs",
                sdkResourcePath = abs,
            )
        }
        return fallback.localFileFor(bundleId, relativePath)
    }

    private fun readPreviewManifestOrNull(bundleId: String): String? {
        val manifest = resolvePreviewFile(bundleId, AssetArtifactSource.MANIFEST_FILE) ?: return null
        return runCatching { manifest.readText() }.getOrNull()?.takeIf { it.isNotBlank() }
    }

    companion object {
        const val LIVE_PREVIEW_DIR: String = "live_preview"

        internal fun resolvePreviewFile(root: File, bundleId: String, relativePath: String): File? {
            val safeBundleId = sanitizeBundleId(bundleId) ?: return null
            val safeRelative = sanitizeBundleRelativePath(relativePath) ?: return null
            val bundleDir = File(root, safeBundleId)
            val target = File(bundleDir, safeRelative)
            val bundleCanonical = runCatching { bundleDir.canonicalPath }.getOrNull() ?: return null
            val targetCanonical = runCatching { target.canonicalPath }.getOrNull() ?: return null
            if (!targetCanonical.startsWith("$bundleCanonical${File.separator}")) {
                return null
            }
            return target.takeIf { it.isFile }
        }
    }

    private fun resolvePreviewFile(bundleId: String, relativePath: String): File? {
        val root = previewRoot ?: return null
        return resolvePreviewFile(root, bundleId, relativePath)
    }

    /** True when the asset exists in live preview storage or the APK fallback tree. */
    fun bundleAssetExists(bundleId: String, relativePath: String): Boolean {
        if (resolvePreviewFile(bundleId, relativePath)?.isFile == true) return true
        val assetFallback = fallback as? AssetArtifactSource
        return assetFallback?.bundleAssetExists(bundleId, relativePath) == true
    }
}