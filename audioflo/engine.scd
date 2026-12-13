// Audioflo: a live pulse driven by how fast Tetris sends triggers.
// Each line from the bridge is an OSC message /audioflo kind level intervalMs.
// Drive is the faster of "triggers in the last second" and "how fast pieces fall".

s = Server(\audioflo, NetAddr("127.0.0.1", 57141));
Server.default = s;
s.options.numInputBusChannels = 0;
s.options.numOutputBusChannels = 2;
s.options.memSize = 65536;
s.options.hardwareBufferSize = 256;
s.options.maxNodes = 1024;

s.waitForBoot({
	var scale;

	SynthDef(\af_tick, {
		arg out = 0, freq = 440, amp = 0.1, decay = 0.12, pan = 0.15;
		var env = EnvGen.kr(Env.perc(0.004, decay), doneAction: 2);
		var tone = Pulse.ar(freq, 0.28, 0.62) + SinOsc.ar(freq * 2, 0, 0.3);
		Out.ar(out, Pan2.ar(tone * env * amp, pan));
	}).add;

	SynthDef(\af_bass, {
		arg out = 0, freq = 55, amp = 0.12;
		var env = EnvGen.kr(Env.perc(0.006, 0.18), doneAction: 2);
		var tone = SinOsc.ar(freq, 0, 0.8) + Pulse.ar(freq * 0.5, 0.4, 0.2);
		Out.ar(out, (tone * env * amp) ! 2);
	}).add;

	// Steady layer. Its level follows how fast triggers are arriving.
	SynthDef(\af_bed, {
		arg out = 0, amp = 0, freq = 110;
		var tone = SinOsc.ar(freq, 0, 0.4) + SinOsc.ar(freq * 1.498, 0, 0.18);
		var air = LPF.ar(PinkNoise.ar(0.15), 900);
		var sig = (tone + air) * Lag.kr(amp, 0.05);
		Out.ar(out, sig ! 2);
	}).add;

	SynthDef(\af_limit, {
		arg bus = 0;
		ReplaceOut.ar(bus, Limiter.ar(In.ar(bus, 2), 0.55, 0.01));
	}).add;

	s.sync;

	Synth(\af_limit, [\bus, 0], s, \addToTail);
	~bed = Synth(\af_bed, [\amp, 0, \freq, 98]);

	scale = [0, 3, 7, 10, 12, 7, 3, 10];
	~events = Array.new;
	~lastTrig = 0;
	~fallHz = 0;
	~level = 1;
	~holding = 1;
	~smooth = 0;
	~nextBass = 0;
	~idx = 0;

	OSCFunc({ |msg|
		var kind, interval, now, rootNote, drive, amp, decay, count;
		kind = msg[1].asString;
		~level = msg[2].asFloat.max(1);
		interval = msg[3].asFloat.max(40);
		now = Main.elapsedTime;
		if (kind == "stop") {
			~holding = 0;
			~events = Array.new;
			~fallHz = 0;
			~smooth = 0;
			if (~bed.notNil) { ~bed.set(\amp, 0) };
		} {
			if (kind == "go") {
				~holding = 1;
			} {
				~holding = 1;
				~lastTrig = now;
				~fallHz = (1000 / interval).min(18);
				~events = ~events.add(now);
				~events = ~events.select({ |t| (now - t) < 1.0 });
				~idx = ~idx + 1;
				count = ~events.size;
				rootNote = 57 + (~level.clip(1, 20) * 0.35);
				// Typing rate and drop rate both push the same control.
				drive = max(count, ~fallHz);
				amp = drive.linlin(1, 12, 0.2, 0.5).clip(0.16, 0.55);
				if (kind == "drop") { amp = (amp * 1.6).clip(0.06, 0.5) };
				if (kind == "clear") { amp = (amp * 1.45).clip(0.06, 0.48) };
				if (kind == "lock") { amp = (amp * 1.15).clip(0.05, 0.42) };
				decay = drive.linlin(1, 14, 0.18, 0.035).clip(0.03, 0.2);
				Synth(\af_tick, [
					\freq, (rootNote + scale.wrapAt(~idx)).midicps,
					\amp, amp,
					\decay, decay,
					\pan, if (~idx.even, { -0.4 }, { 0.4 })
				]);
			};
		};
	}, '/audioflo').fix;

	Routine({
		loop {
			var now, count, target, rootNote, amp, gap, bed;
			now = Main.elapsedTime;
			~events = ~events.select({ |t| (now - t) < 1.0 });
			count = ~events.size;
			if ((~holding > 0) and: { (now - ~lastTrig) < 0.8 }) {
				target = max(count, ~fallHz);
			} {
				target = count * 0.2;
			};
			~smooth = ~smooth + ((target - ~smooth) * 0.35);
			rootNote = 45 + (~level.clip(1, 20) * 0.3);
			amp = ~smooth.linlin(0.8, 12, 0.06, 0.4).clip(0, 0.4);
			bed = ~smooth.linlin(0.6, 11, 0.045, 0.38).clip(0, 0.38);
			if (~bed.notNil) {
				~bed.set(\amp, bed, \freq, (rootNote - 12).midicps);
			};
			if ((~smooth > 1.2) and: { now >= ~nextBass }) {
				Synth(\af_bass, [\freq, rootNote.midicps, \amp, amp.max(0.05)]);
				// Faster play shortens the clock. Slow play stays sparse.
				gap = (1.3 / ~smooth.max(1.2)).clip(0.07, 0.7);
				~nextBass = now + gap;
			};
			0.05.wait;
		};
	}).play;

	("port " ++ NetAddr.langPort).postln;
	File.use("~/.local/state/omarchy/audioflo.ready".standardizePath, "w", { |f|
		f.write(NetAddr.langPort.asString ++ "\n");
	});
	"Audioflo ready".postln;
});
