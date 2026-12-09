package com.bpla.threat.tcc;

import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.LivingEntity;

import java.lang.reflect.Method;
import java.lang.reflect.Modifier;

/** Взмах рукой у моба (в 26.3 у swing появился параметр анимации — берём стандартную). */
public final class Swing {
    private Swing() {
    }

    private static Method method;
    private static Object anim;
    private static boolean tried;

    public static void main(LivingEntity e) {
        if (!tried) {
            tried = true;
            try {
                for (Method m : LivingEntity.class.getMethods()) {
                    if (!m.getName().equals("swing") || m.getParameterCount() != 3) continue;
                    Class<?> a = m.getParameterTypes()[1];
                    for (var f : a.getFields())
                        if (Modifier.isStatic(f.getModifiers()) && f.getType() == a) {
                            anim = f.get(null);
                            break;
                        }
                    if (anim == null)
                        for (Method k : a.getMethods())
                            if (Modifier.isStatic(k.getModifiers()) && k.getReturnType() == a && k.getParameterCount() == 0) {
                                anim = k.invoke(null);
                                break;
                            }
                    method = m;
                    break;
                }
            } catch (Exception ignored) {
            }
        }
        if (method == null || anim == null) return;
        try {
            method.invoke(e, InteractionHand.MAIN_HAND, anim, true);
        } catch (Exception ignored) {
        }
    }
}
