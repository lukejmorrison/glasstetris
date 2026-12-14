// Audioflo plays Glassline, an original D-minor synthwave theme.
// Each line from the bridge is an OSC message /audioflo kind level intervalMs.
// intervalMs is the drop clock. Trigger rate nudges tempo and volume.
// From levelB, bars 5-8 use the B voices. stop pauses; go restarts the hook.

~scriptDir = thisProcess.nowExecutingPath.dirname;

~loadTheme = { |path|
	var theme, voice, text;
	theme = (
		voices: Dictionary.new,
		loopSteps: 128,
		bpmSlow: 120,
		bpmFast: 176,
		intervalSlow: 780,
		intervalFast: 95,
		driveBoost: 0.16,
		levelB: 5
	);
	voice = nil;
	if (File.exists(path).not) {
		Error("missing " ++ path).throw;
	};
	text = File.readAllString(path);
	text.split($\n).do { |raw|
		var line, parts, key, nums;
		line = raw.stripWhiteSpace;
		if (line.size > 0 and: { line.beginsWith("#").not } and: { line.beginsWith("//").not }) {
			parts = line.split($ );
			key = parts[0];
			if (key == "voice") {
				voice = parts[1].asSymbol;
				theme.voices[voice] = Array.new;
			} {
				if (key == "end") {
					voice = nil;
				} {
					if (voice.notNil) {
						nums = parts.collect { |part| part.asFloat };
						theme.voices[voice] = theme.voices[voice].add(nums);
					} {
						theme[key.asSymbol] = parts[1].asFloat;
					};
				};
			};
		};
	};
	theme.loopSteps = theme.loopSteps.asInteger;
	theme.levelB = theme.levelB.asInteger;
	theme;
};

~themePath = ~scriptDir +/+ "theme.seq";
~theme = ~loadTheme.(~themePath);
~loopSteps = ~theme.loopSteps;
("loaded " ++ ~theme.voices[\lead].size.asString ++ " lead").postln;

// Same map as theme.py step_seconds: 16th = 60/bpm/4.
// bpm moves from bpmSlow at intervalSlow to bpmFast at intervalFast,
// then *= 1 + drive/12*driveBoost, clipped to 96..210.
~stepDur = {
	var interval, span, t, rate, drive;
	interval = ~fallInterval.clip(~theme.intervalFast, ~theme.intervalSlow);
	span = ~theme.intervalSlow - ~theme.intervalFast;
	t = if (span <= 0, { 0 }, { (~theme.intervalSlow - interval) / span });
	rate = ~theme.bpmSlow + (t * (~theme.bpmFast - ~theme.bpmSlow));
	drive = ~smooth.clip(0, 12);
	rate = rate * (1 + ((drive / 12) * ~theme.driveBoost));
	rate = rate.clip(96, 210);
	60 / rate / 4;
};

~notesAt = { |voice, step|
	var bank, alt, events;
	bank = voice;
	if ((step >= 64) and: { ~level >= ~theme.levelB }) {
		alt = (voice.asString ++ "B").asSymbol;
		if (~theme.voices[alt].notNil) { bank = alt };
	};
	events = ~theme.voices[bank];
	if (events.isNil) {
		[]
	} {
		events.select { |ev| ev[0].asInteger == step }
	};
};

~fallInterval = 780;
~level = 1;
~holding = 0;
~smooth = 0;
~step = 0;
~events = Array.new;
~lastTrig = 0;
~fallHz = 0;

s = Server(\audioflo, NetAddr("127.0.0.1", 57141));
Server.default = s;
s.options.numInputBusChannels = 0;
s.options.numOutputBusChannels = 2;
s.options.memSize = 65536;
s.options.hardwareBufferSize = 256;
s.options.maxNodes = 1024;

s.waitForBoot({
	SynthDef(\af_lead, {
		arg out = 0, freq = 440, amp = 0.12, dur = 0.4, pan = -0.12;
		var hold = (dur - 0.04).max(0.03);
		var body = EnvGen.kr(Env.linen(0.012, hold, 0.06));
		var life = EnvGen.kr(Env.linen(0.001, hold + 0.62, 0.05), doneAction: 2);
		var saw = Saw.ar(freq) + (Saw.ar(freq * 1.007) * 0.75);
		var filtered = RLPF.ar(saw, (freq * 5).clip(900, 4200), 0.32);
		var chorus = DelayC.ar(filtered, 0.03, LFTri.kr(0.28).range(0.007, 0.016));
		var dry = (filtered + chorus) * 0.5 * body;
		var echo = CombC.ar(dry, 0.5, 0.18, 0.55);
		var sig = (dry * 0.82) + (echo * 0.48);
		Out.ar(out, Pan2.ar(sig * life * amp, pan));
	}).add;

	SynthDef(\af_pad, {
		arg out = 0, freq = 146, amp = 0.06, dur = 1.2;
		var hold = (dur - 0.28).max(0.12);
		var env = EnvGen.kr(Env.linen(0.16, hold, 0.32), doneAction: 2);
		var saws = Mix(Saw.ar(freq * [0.992, 0.997, 1, 1.004, 1.009])) * 0.22;
		var cutoff = SinOsc.kr(0.15).range(190, 920);
		var tone = RLPF.ar(saws, cutoff, 0.42);
		Out.ar(out, (tone * env * amp) ! 2);
	}).add;

	SynthDef(\af_bass, {
		arg out = 0, freq = 73, amp = 0.16, dur = 0.12;
		var decay = (dur * 0.92).max(0.03);
		var env = EnvGen.kr(Env.perc(0.003, decay), doneAction: 2);
		var eg = EnvGen.kr(Env.perc(0.002, decay * 0.65));
		var tone = RLPF.ar(Saw.ar(freq), (eg * 1500) + 110, 0.26);
		Out.ar(out, (tone * env * amp) ! 2);
	}).add;

	SynthDef(\af_kick, {
		arg out = 0, amp = 0.4;
		var env = EnvGen.kr(Env.perc(0.001, 0.24), doneAction: 2);
		var pitch = (EnvGen.kr(Env.perc(0.001, 0.09)) * 110) + 46;
		var body = SinOsc.ar(pitch);
		var click = HPF.ar(WhiteNoise.ar, 1800) * EnvGen.kr(Env.perc(0.001, 0.012));
		Out.ar(out, (((body * 0.92) + (click * 0.22)) * env * amp) ! 2);
	}).add;

	SynthDef(\af_snare, {
		arg out = 0, amp = 0.26;
		var nEnv = EnvGen.kr(Env.perc(0.001, 0.1));
		var noise = BPF.ar(WhiteNoise.ar, 1680, 0.55) + (HPF.ar(WhiteNoise.ar, 4200) * 0.35);
		var body = SinOsc.ar(188) * EnvGen.kr(Env.perc(0.001, 0.07));
		var dry = (noise * nEnv) + (body * 0.35);
		var room = Mix(CombC.ar(dry, 0.06, [0.029, 0.037, 0.044], 0.35));
		var gate = EnvGen.kr(Env([0, 1, 1, 0], [0.004, 0.16, 0.018]), doneAction: 2);
		Out.ar(out, (((dry * 0.62) + (room * gate)) * amp) ! 2);
	}).add;

	SynthDef(\af_hat, {
		arg out = 0, amp = 0.05;
		var env = EnvGen.kr(Env.perc(0.001, 0.028), doneAction: 2);
		var tone = HPF.ar(WhiteNoise.ar, 7200);
		Out.ar(out, (tone * env * amp) ! 2);
	}).add;

	SynthDef(\af_limit, {
		arg bus = 0;
		ReplaceOut.ar(bus, Limiter.ar(In.ar(bus, 2), 0.55, 0.01));
	}).add;

	s.sync;

	Synth(\af_limit, [\bus, 0], s, \addToTail);

	~playStep = { |step, dur|
		var master;
		master = ~smooth.linlin(0.4, 12, 0.35, 1).clip(0.28, 1);
		~notesAt.(\lead, step).do { |ev|
			Synth(\af_lead, [
				\freq, ev[1].midicps,
				\amp, master * 0.22,
				\dur, dur * ev[2],
				\pan, -0.12
			]);
		};
		~notesAt.(\pad, step).do { |ev|
			Synth(\af_pad, [
				\freq, ev[1].midicps,
				\amp, master * 0.08,
				\dur, dur * ev[2]
			]);
		};
		~notesAt.(\bass, step).do { |ev|
			Synth(\af_bass, [
				\freq, ev[1].midicps,
				\amp, master * 0.13,
				\dur, dur * ev[2]
			]);
		};
		~notesAt.(\drum, step).do { |ev|
			var kind = ev[1].round.asInteger;
			if (kind == 0) {
				Synth(\af_kick, [\amp, master * 0.2]);
			} {
				if (kind == 1) {
					Synth(\af_snare, [\amp, master * 0.16]);
				} {
					Synth(\af_hat, [\amp, master * 0.05]);
				};
			};
		};
	};

	OSCFunc({ |msg|
		var kind, interval, now;
		kind = msg[1].asString;
		~level = msg[2].asFloat.max(1);
		interval = msg[3].asFloat.max(40);
		~fallInterval = interval.min(4000);
		~fallHz = (1000 / ~fallInterval).min(18);
		now = Main.elapsedTime;
		if (kind == "stop") {
			~holding = 0;
			~events = Array.new;
			~fallHz = 0;
			~smooth = 0;
		} {
			if (kind == "go") {
				~holding = 1;
				~lastTrig = now;
				~step = 0;
				if (~smooth < 1) { ~smooth = 1 };
			} {
				~holding = 1;
				~lastTrig = now;
				~events = ~events.add(now);
				~events = ~events.select({ |t| (now - t) < 1.0 });
			};
		};
	}, '/audioflo').fix;

	// Drive is still the faster of "triggers in the last second" and the drop rate.
	Routine({
		loop {
			var now, count, target;
			now = Main.elapsedTime;
			~events = ~events.select({ |t| (now - t) < 1.0 });
			count = ~events.size;
			if ((~holding > 0) and: { (now - ~lastTrig) < 0.8 }) {
				target = max(count, ~fallHz);
			} {
				target = count * 0.2;
			};
			~smooth = ~smooth + ((target - ~smooth) * 0.35);
			0.05.wait;
		};
	}).play;

	Routine({
		loop {
			var dur;
			if (~holding > 0) {
				dur = ~stepDur.value;
				~playStep.(~step, dur);
				~step = (~step + 1).mod(~loopSteps);
				dur.wait;
			} {
				0.05.wait;
			};
		};
	}).play;

	("theme " ++ ~theme.voices[\lead].size.asString ++ " lead").postln;
	("port " ++ NetAddr.langPort).postln;
	File.use("~/.local/state/omarchy/audioflo.ready".standardizePath, "w", { |f|
		f.write(NetAddr.langPort.asString ++ "\n");
	});
	"Audioflo ready".postln;
});
