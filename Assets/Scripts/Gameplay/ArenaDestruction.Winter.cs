using System.Collections.Generic;
using UnityEngine;

namespace Vigilante8.Gameplay
{
    public sealed partial class ArenaDestruction
    {
        // StartSign, FinishSign, Bobsled and Slalom restore child 1 (trigger 3)
        // even when the rendered gate has gone. Keep its source volume separate
        // from the solid mesh so a shot cannot close either route.
        private sealed class GateRun
        {
            public int nextBobsled, nextSlalom, bobsledStart, slalomStart;
            public ArenaBreakable inside;
        }

        private readonly Dictionary<VehicleDrive, GateRun> raceRuns = new();
        private List<(ArenaBreakable gate, Bounds zone)> winterGates;
        private ArenaBreakable winterScoreboard;
        private int scorePulse, raceClock, bestBobsled = 1800, bestSlalom = 3600;
        private Color raceSignal;

        private void ReadWinterGates()
        {
            winterGates = new();
            foreach (var item in items)
            {
                if (item == null || item.Stage != "winter_games" || !item.transform.IsChildOf(transform)) continue;
                // OLYMPIC CBB 122,124,146,166,170 plus offsets of their local child.
                Bounds zone;
                switch (item.SourceName)
                {
                    case "SlalomG_1":
                    case "SlalomG_2":
                        zone = new Bounds(new Vector3(13.8161f, -2.20475f, .001f),
                            new Vector3(24.7586f, 6.8835f, 2.0479f));
                        break;
                    case "BobsledGate":
                        zone = new Bounds(new Vector3(-.01475f, -13.2905f, 0),
                            new Vector3(41.8973f, 25.9436f, 2.5823f));
                        break;
                    case "StartSign":
                        zone = new Bounds(new Vector3(.0001f, -4.44805f, 0),
                            new Vector3(20.4376f, 10.7721f, 2.5823f));
                        break;
                    case "FinishSign":
                        zone = new Bounds(new Vector3(-.02595f, -4.65055f, 0),
                            new Vector3(20.4377f, 10.7721f, 2.5823f));
                        break;
                    case "Scoreboard":
                        winterScoreboard = item;
                        continue;
                    default:
                        continue;
                }
                winterGates.Add((item, zone));
            }
        }

        private void CheckWinterGates()
        {
            raceClock++;
            if (scorePulse > 0 && --scorePulse % 30 == 0 &&
                winterScoreboard != null && !winterScoreboard.Destroyed)
                Burst(winterScoreboard.transform.position, raceSignal, 3);
            foreach (var car in stageCars)
            {
                if (!ActiveCar(car)) continue;
                if (!raceRuns.TryGetValue(car, out var run)) raceRuns[car] = run = new GateRun();
                ArenaBreakable contact = null;
                foreach (var (gate, zone) in winterGates)
                {
                    if (gate == null || !gate.transform.IsChildOf(transform)) continue;
                    var local = gate.transform.InverseTransformPoint(car.transform.position);
                    if (zone.SqrDistance(local) > 1f) continue;
                    contact = gate;
                    break;
                }
                if (contact != null && run.inside != contact) PassGate(run, contact);
                run.inside = contact;
            }
        }

        private void PassGate(GateRun run, ArenaBreakable gate)
        {
            int id = gate.ObjectId;
            switch (gate.SourceName)
            {
                case "StartSign" when id == 33:
                    run.bobsledStart = raceClock;
                    run.nextBobsled = 34;
                    break;
                case "StartSign" when id == 40:
                    run.slalomStart = raceClock;
                    run.nextSlalom = 97;
                    break;
                case "BobsledGate" when id == run.nextBobsled:
                    run.nextBobsled++;
                    break;
                case "SlalomG_1":
                case "SlalomG_2":
                    if (run.nextSlalom == 97 && id == 65) run.nextSlalom = 65;
                    if (id != run.nextSlalom) return;
                    run.nextSlalom++;
                    break;
                case "FinishSign" when id == 39 && run.nextBobsled != 0:
                    FinishRace(run.nextBobsled == 39, raceClock - run.bobsledStart, ref bestBobsled);
                    run.nextBobsled = 0;
                    break;
                case "FinishSign" when id == 41 && run.nextSlalom != 0:
                    FinishRace(run.nextSlalom == 73 || run.nextSlalom == 105,
                        raceClock - run.slalomStart, ref bestSlalom);
                    run.nextSlalom = 0;
                    break;
                default:
                    return;
            }
            Burst(gate.transform.position, Steam, 1.2f);
        }

        private void FinishRace(bool valid, int elapsed, ref int best)
        {
            bool record = valid && elapsed < best;
            raceSignal = !valid ? Color.red : record ? Spectral : Plasma;
            scorePulse = 600;
            if (!record) return;
            best = elapsed;
            // Reward markers 400, 401 and 402 in OLYMPIC.unity.
            DropAt(transform.TransformPoint(5900.9432f, -273.408f, 8204.7872f));
            DropAt(transform.TransformPoint(5915.0064f, -278.0279f, 8204.792f));
            DropAt(transform.TransformPoint(5888.5328f, -277.7177f, 8204.8208f));
        }
    }
}
