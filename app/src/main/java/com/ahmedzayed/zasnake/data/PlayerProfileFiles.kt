package com.ahmedzayed.zasnake.data

import java.io.File
import java.io.FileOutputStream
import java.nio.charset.StandardCharsets
import java.security.MessageDigest

/**
 * Local progress is isolated by Google's Play Games player ID, never by a Gmail address.
 * The original unscoped save remains on disk as a recovery copy after migration.
 *
 * Account changes never copy an existing player's data to a different player. The
 * pre-upgrade unscoped files can be claimed by exactly one original/first-bound
 * player, and subsequent retries cannot replace newer per-player checkpoints.
 */
class PlayerProfileFiles(private val filesDir: File) {
    private val legacyDir = File(filesDir, "za_snake")
    private val ownerFile = File(legacyDir, "legacy_progress_owner_v1")

    fun keyFor(playerId: String): String {
        require(playerId.isNotBlank() && playerId.length <= 256) { "invalid_pgs_player" }
        return MessageDigest.getInstance("SHA-256")
            .digest(playerId.toByteArray(StandardCharsets.UTF_8))
            .joinToString("") { "%02x".format(it.toInt() and 0xff) }
    }

    fun directoryFor(playerId: String): File =
        directoryForKey(keyFor(playerId))

    fun directoryForKey(profileKey: String): File {
        require(profileKey.matches(Regex("[0-9a-f]{64}"))) { "invalid_profile_key" }
        return File(File(legacyDir, "players"), profileKey)
    }

    /** Idempotent, crash-retryable copy. Never deletes legacy data or overwrites account data. */
    @Synchronized
    fun claimLegacyFor(playerId: String) {
        val key = keyFor(playerId)
        val existingOwner = if (ownerFile.exists()) ownerFile.readText(StandardCharsets.UTF_8).trim() else null
        if (existingOwner != null) {
            require(existingOwner.matches(Regex("[0-9a-f]{64}"))) { "invalid_legacy_owner" }
            if (existingOwner != key) return
        } else {
            legacyDir.mkdirs()
            // Record the sole owner BEFORE copying, so an interrupted migration
            // never lets another account adopt the previous player's data.
            atomicCopyText(ownerFile, key)
        }
        val destDir = directoryForKey(key)
        for (name in listOf("current_round.json", "player_stats.json", "round_tombstone.json")) {
            // android.util.AtomicFile may have a .bak after a process crash.
            for (fileName in listOf(name, "$name.bak")) {
                val source = File(legacyDir, fileName)
                val target = File(destDir, fileName)
                if (source.isFile && !target.exists()) atomicCopy(source, target)
            }
        }
    }

    private fun atomicCopyText(target: File, text: String) {
        val parent = target.parentFile ?: error("missing_parent")
        check(parent.isDirectory || parent.mkdirs()) { "profile_directory_unavailable" }
        val temporary = File.createTempFile(".profile-", ".tmp", parent)
        try {
            FileOutputStream(temporary).use {
                it.write(text.toByteArray(StandardCharsets.UTF_8))
                it.fd.sync()
            }
            check(!target.exists()) { "profile_owner_race" }
            check(temporary.renameTo(target)) { "profile_owner_write_failed" }
        } finally { temporary.delete() }
    }

    private fun atomicCopy(source: File, target: File) {
        val parent = target.parentFile ?: error("missing_parent")
        check(parent.isDirectory || parent.mkdirs()) { "profile_directory_unavailable" }
        val temporary = File.createTempFile(".progress-", ".tmp", parent)
        try {
            source.inputStream().use { from ->
                FileOutputStream(temporary).use { to ->
                    from.copyTo(to)
                    to.fd.sync()
                }
            }
            if (!target.exists()) check(temporary.renameTo(target)) { "profile_copy_failed" }
        } finally { temporary.delete() }
    }
}
