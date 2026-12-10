package com.bpla.threat.client;

import net.minecraft.client.renderer.entity.state.HumanoidRenderState;

public class PerformerRenderState extends HumanoidRenderState {
    public int role, look, idx, move;
    public boolean dancing;
    /** Доли от начала номера (дробные) — для синхронных движений. */
    public float beat;
}
