#!/usr/bin/env bash
# Справка по API игры для робота-игрока (временная, как ci/inspect.sh).
C=$(find ~/.gradle -name "minecraft-common-deobf-*.jar" | grep -v sources | head -1)
K=$(find ~/.gradle -name "minecraft-clientonly-deobf-*.jar" | grep -v sources | head -1)
CP="$C:$K:$(find ~/.gradle -name 'fabric-client-gametest-api-v1*.jar' | grep -v sources | head -1)"
j(){ echo "=== $1"; javap -classpath "$CP" "${2:--public}" "$1" 2>&1 | grep -E "${3:-.}"; }
P=net.minecraft.network.protocol.game
for c in ClientboundSoundPacket ClientboundSoundEntityPacket ClientboundStopSoundPacket ClientboundSetActionBarTextPacket ClientboundSystemChatPacket ClientboundSetTitleTextPacket ClientboundBossEventPacket ClientboundSetSubtitleTextPacket; do j $P.$c; done
j net.minecraft.network.protocol.BundlePacket
j net.minecraft.network.Connection -private "channel|disconnect|isConnected"
j net.minecraft.client.multiplayer.ClientPacketListener -public "Connection|sendCommand|sendChat|getLevel"
j net.minecraft.client.multiplayer.ClientCommonPacketListenerImpl -protected
j net.minecraft.client.Minecraft -public "disconnect|getConnection|User|LocalPlayer|ClientLevel|gui|Gui|getSingleplayerServer|resize|options"
j net.minecraft.client.gui.Gui
j net.minecraft.client.gui.Hud
j net.minecraft.client.gui.screens.ConnectScreen
j net.minecraft.client.gui.screens.DeathScreen
j net.minecraft.client.gui.screens.DisconnectedScreen -private
j net.minecraft.client.player.LocalPlayer -public "respawn|isUnderWater|getHealth"
j net.minecraft.client.gui.components.BossHealthOverlay -private
j net.minecraft.client.gui.components.ChatComponent -public
j net.minecraft.server.players.PlayerList -public "getPlayer|save|respawn"
j net.minecraft.server.level.ServerPlayer -public "respawn|disconnect|gameMode|getHealth|isInWall"
j net.minecraft.world.entity.LivingEntity -public "getHealth|isInWall|hurtServer"
j net.minecraft.world.entity.Entity -public "isInWall|getY\(|position\(|level\("
j net.minecraft.world.entity.player.Player -public "Abilities|getInventory"
j net.minecraft.world.TickRateManager
j net.minecraft.server.ServerTickRateManager
j net.minecraft.server.MinecraftServer -public "Tick|tick|save"
j net.minecraft.client.multiplayer.ServerData
j net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions
j net.fabricmc.fabric.api.client.gametest.v1.TestInput
j net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldBuilder
j net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave
j net.fabricmc.fabric.api.client.gametest.v1.context.TestServerConnection
j net.minecraft.world.level.ItemLike
j net.minecraft.core.Holder -public "getRegisteredName|unwrapKey|value"
j net.minecraft.sounds.SoundEvent
j net.minecraft.client.gui.components.AbstractSelectionList -public "scroll|Scroll|getRow"
