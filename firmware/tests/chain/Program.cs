// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// SPDX-License-Identifier: MIT
// <the app's recording or -> <the one over USB or -> <folder the export goes into>
using BalanceControl.Core.Recording;

static string? File(string arg) => arg == "-" ? null : arg;
var done = new RecordingExport(new Sanitiser()).Write(File(args[0]), File(args[1]), args[2]);
Console.WriteLine(done.Message);
Console.WriteLine(done.Folder);
return done.Success ? 0 : 1;
