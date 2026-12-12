package com.ahmedzayed.zasnake.data

import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.io.File
import java.nio.file.Files

/** Filesystem-level regression tests: no real Google account or device data is used. */
class PlayerProfileFilesTest {
    private lateinit var root: File
    private lateinit var profiles: PlayerProfileFiles

    @Before fun setUp() {
        root = Files.createTempDirectory("zasnake-profiles-test-").toFile()
        profiles = PlayerProfileFiles(root)
    }

    @After fun tearDown() {
        root.deleteRecursively()
    }

    @Test fun switchAccount_preservesOriginalAndDoesNotShareProgress() {
        val old = profiles.directoryFor("player-A")
        File(old, "player_stats.json").apply { parentFile!!.mkdirs(); writeText("A-stats") }
        File(old, "current_round.json").writeText("A-round")
        val other = profiles.directoryFor("player-B")
        assertNotEquals(old.canonicalPath, other.canonicalPath)
        assertFalse(File(other, "player_stats.json").exists())
        assertFalse(File(other, "current_round.json").exists())
        File(other, "player_stats.json").apply { parentFile!!.mkdirs(); writeText("B-stats") }
        assertEquals("A-stats", File(old, "player_stats.json").readText())
        assertEquals("A-round", File(old, "current_round.json").readText())
    }

    @Test fun switchBack_restoresAllOriginalFilesWithoutMerging() {
        val a = profiles.directoryFor("player-A")
        val b = profiles.directoryFor("player-B")
        for (name in listOf("player_stats.json", "current_round.json", "round_tombstone.json")) {
            File(a, name).apply { parentFile!!.mkdirs(); writeText("A:$name") }
            File(b, name).apply { parentFile!!.mkdirs(); writeText("B:$name") }
        }
        for (name in listOf("player_stats.json", "current_round.json", "round_tombstone.json")) {
            assertEquals("A:$name", File(profiles.directoryFor("player-A"), name).readText())
            assertEquals("B:$name", File(profiles.directoryFor("player-B"), name).readText())
        }
    }

    @Test fun newAccountWithNoData_startsEmptyEvenWhenOldLegacyDataExists() {
        val legacy = File(root, "za_snake")
        legacy.mkdirs()
        File(legacy, "player_stats.json").writeText("legacy-stats")
        profiles.claimLegacyFor("player-A")
        val b = profiles.directoryFor("brand-new-player")
        assertFalse(File(b, "player_stats.json").exists())
        assertFalse(File(b, "current_round.json").exists())
        assertEquals("legacy-stats", File(legacy, "player_stats.json").readText())
    }

    @Test fun preUpdateDeviceData_isCopiedOnceToItsOriginalBoundPlayerAndNeverDeleted() {
        val legacy = File(root, "za_snake").apply { mkdirs() }
        File(legacy, "player_stats.json").writeText("old-stats")
        File(legacy, "current_round.json").writeText("old-round")
        File(legacy, "round_tombstone.json").writeText("old-tombstone")
        profiles.claimLegacyFor("original-player")
        val a = profiles.directoryFor("original-player")
        assertEquals("old-stats", File(a, "player_stats.json").readText())
        assertEquals("old-round", File(a, "current_round.json").readText())
        assertEquals("old-tombstone", File(a, "round_tombstone.json").readText())

        // A delayed migration/retry must not overwrite a newer checkpoint.
        File(a, "player_stats.json").writeText("newer-stats")
        profiles.claimLegacyFor("original-player")
        profiles.claimLegacyFor("second-player")
        assertEquals("newer-stats", File(a, "player_stats.json").readText())
        assertFalse(File(profiles.directoryFor("second-player"), "player_stats.json").exists())
        assertTrue(File(legacy, "player_stats.json").exists())
    }

    @Test fun filenamesContainOnlyHashedPlayerKey_notRawPgsIdentifier() {
        val playerId = "internal-player-raw-id"
        val name = profiles.directoryFor(playerId).name
        assertTrue(name.matches(Regex("[0-9a-f]{64}")))
        assertFalse(name.contains(playerId))
    }
}
