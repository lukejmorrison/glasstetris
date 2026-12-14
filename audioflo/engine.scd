// Audioflo plays Glassline, an original 4-voice chiptune.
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
	SynthDef(\af_pulse, {
		arg out = 0, freq = 440, amp = 0.1, dur = 0.2, duty = 0.25, pan = 0;
		var hold = (dur - 0.014).max(0.008);
		var env = EnvGen.kr(Env.linen(0.004, hold, 0.01), doneAction: 2);
		var tone = Pulse.ar(freq, duty.clip(0.05, 0.95));
		Out.ar(out, Pan2.ar(tone * env * amp, pan));
	}).add;

	SynthDef(\af_tri, {
		arg out = 0, freq = 110, amp = 0.12, dur = 0.12;
		var hold = (dur - 0.01).max(0.008);
		var env = EnvGen.kr(Env.linen(0.001, hold, 0.008), doneAction: 2);
		var tone = LFTri.ar(freq);
		Out.ar(out, Pan2.ar(tone * env * amp, 0));
	}).add;

	SynthDef(\af_noise, {
		arg out = 0, kind = 2, amp = 0.08;
		var idx = kind.round.clip(0, 2);
		var decay = Select.kr(idx, [0.05, 0.11, 0.02]);
		var cutoff = Select.kr(idx, [320, 2200, 6500]);
		var env = EnvGen.kr(Env.perc(0.001, decay), doneAction: 2);
		var tone = LPF.ar(WhiteNoise.ar, cutoff);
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
			Synth(\af_pulse, [
				\freq, ev[1].midicps,
				\amp, master * 0.24,
				\dur, dur * ev[2],
				\duty, ev[3] ? 0.25,
				\pan, -0.08
			]);
		};
		~notesAt.(\pulse, step).do { |ev|
			Synth(\af_pulse, [
				\freq, ev[1].midicps,
				\amp, master * 0.07,
				\dur, dur * ev[2],
				\duty, ev[3] ? 0.5,
				\pan, 0.12
			]);
		};
		~notesAt.(\bass, step).do { |ev|
			Synth(\af_tri, [
				\freq, ev[1].midicps,
				\amp, master * 0.11,
				\dur, dur * ev[2]
			]);
		};
		~notesAt.(\noise, step).do { |ev|
			Synth(\af_noise, [\kind, ev[1], \amp, master * 0.08]);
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
