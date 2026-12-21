import SwiftUI
import Metal
import UniformTypeIdentifiers

@main
struct Formatus: App {
    var body: some Scene {
        Window("Privus Formatus", id: "main") {
            Studio().frame(minWidth: 850, minHeight: 590)
                .tint(Color(red: 0.12, green: 0.52, blue: 0.48))
        }.defaultSize(width: 1000, height: 700)
    }
}

enum Destination: String, Identifiable, CaseIterable {
    case create = "Create", models = "Models", knowledge = "Knowledge", settings = "Settings"
    var id: Self { self }
    var icon: String {
        switch self {
        case .create: "plus.square"
        case .models: "square.stack.3d.up"
        case .knowledge: "books.vertical"
        case .settings: "gearshape"
        }
    }
}

@MainActor @Observable
final class Library {
    var data = ResultData()
    var screen: Destination? = .create
    var selection = Set<String>()
    var objective = ""
    var mode = "auto"
    var busy = false
    var message: String?
    var pending: Task<Void, Never>?
    var jobs: [Job] { data.jobs ?? [] }
    var sources: [Source] { data.sources ?? [] }
    var active: Job? { jobs.first(where: \.active) }

    func refresh(_ recover: Bool = false) async {
        do {
            let result = try await Worker.call(Request(method: recover ? "recover" : "state"))
            if !Task.isCancelled { data = result }
        } catch {
            if recover { await refresh() }
            else if !Task.isCancelled { message = error.localizedDescription }
        }
    }

    func perform(_ request: Request, answer: ((String) -> Void)? = nil) {
        guard !busy || ["pause","cancel"].contains(request.method) else { return }
        let control = ["pause","cancel"].contains(request.method)
        if !control { busy = true }
        let task = Task {
            defer { if !control { busy = false; pending = nil } }
            do {
                let response = try await Worker.call(request)
                guard !Task.isCancelled else { return }
                if let result = response.answer {
                    if let answer { answer(result) } else { message = result }
                } else {
                    data = response
                    selection.formIntersection(sources.map(\.id))
                    selection.formUnion(response.added ?? [])
                }
                if ["create","resume"].contains(request.method), jobs.first?.usable == true { screen = .models }
            } catch {
                if !Task.isCancelled { message = error.localizedDescription }
                await refresh(true)
            }
        }
        if !control { pending = task }
    }

    func sample() {
        guard let samples = Bundle.main.resourceURL?.appendingPathComponent("Samples") else { return }
        objective = "Create an AI that extracts purchase-order part numbers and quantities into valid JSON."
        selection.removeAll()
        attach(["handbook.txt","mixed-orders.csv"].map { samples.appendingPathComponent($0) })
    }

    func choose(_ method: String, id: String? = nil) {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = method != "add"
        panel.canChooseFiles = method == "add"
        panel.allowsMultipleSelection = method == "add"
        panel.resolvesAliases = false
        if method == "add" {
            panel.allowedContentTypes = ["txt","md","csv","json","jsonl"].compactMap { UTType(filenameExtension:$0) }
            panel.message = "Select authorized local files. Formatus stores a private snapshot."
        } else {
            panel.message = method == "install" ? "Select the approved Qwen pack folder." :
                "Choose a private destination. Exports can include source data or memorized information."
        }
        guard panel.runModal() == .OK else { return }
        if method == "add" { attach(panel.urls) }
        else { perform(Request(method: method,id:id,path:panel.url?.path)) }
    }
    func attach(_ urls: [URL]) {
        guard urls.allSatisfy(\.isFileURL) else { message = "Choose local files only."; return }
        perform(Request(method:"add", paths:urls.map(\.path)))
    }
}

struct Studio: View {
    @State private var lib = Library()
    @State private var deleteRequest: Request?
    @State private var selected: String?
    @State private var targeted = false
    @State private var pressure = "Monitoring"
    @State private var monitor: DispatchSourceMemoryPressure?

    var body: some View {
        @Bindable var library = lib
        NavigationSplitView {
            List(Destination.allCases, selection:$library.screen) { item in
                Label(item.rawValue, systemImage:item.icon).tag(item).padding(.vertical,5)
            }
            .navigationSplitViewColumnWidth(min:165, ideal:190, max:230)
            .safeAreaInset(edge:.bottom, alignment:.leading) {
                Label("Offline",systemImage:"network.slash").foregroundStyle(.secondary)
                    .help("Local files only. Network access is denied for the worker.").padding()
            }
        } detail: {
            ScrollView {
                VStack(alignment:.leading, spacing:22) {
                    switch lib.screen ?? .create {
                    case .create: create
                    case .models: models
                    case .knowledge: knowledge
                    case .settings: settings
                    }
                }.frame(maxWidth:700, alignment:.leading).padding(36).frame(maxWidth:.infinity)
            }
            .toolbar {
                if lib.busy { ProgressView().controlSize(.small).accessibilityLabel("Working locally") }
                Button("Refresh",systemImage:"arrow.clockwise") { Task { await lib.refresh(true) } }
                    .keyboardShortcut("r").disabled(lib.busy)
            }
        }
        .task {
            await lib.refresh(true)
            while !Task.isCancelled {
                try? await Task.sleep(for:.seconds(2))
                if lib.busy || lib.active != nil { await lib.refresh() }
            }
        }
        .onAppear {
            let source = DispatchSource.makeMemoryPressureSource(eventMask:[.normal,.warning,.critical],queue:.main)
            source.setEventHandler {
                pressure = source.data.contains(.critical) ? "Critical" : source.data.contains(.warning) ? "High" : "Normal"
            }
            source.resume()
            monitor = source
        }
        .onDisappear {
            monitor?.setEventHandler(handler:nil)
            monitor?.cancel()
            monitor = nil
        }
        .onChange(of:lib.jobs.first?.id) { _, id in selected = id }
        .alert("Privus Formatus",isPresented:Binding(get:{lib.message != nil},set:{if !$0 {lib.message = nil}})) {
            Button("OK") { lib.message = nil }
        } message: { Text(lib.message ?? "") }
        .confirmationDialog("Remove this local copy?",isPresented:Binding(get:{deleteRequest != nil},set:{if !$0 {deleteRequest=nil}}),presenting:deleteRequest) { request in
            Button("Delete",role:.destructive) { lib.perform(request) }
        } message: { _ in
            Text("This permanently removes local data. Exported copies remain. Removing a source cannot erase information learned by weights.")
        }
    }

    @ViewBuilder var create: some View {
        @Bindable var library = lib
        if let job = lib.active ?? lib.jobs.first(where:{$0.state == "Paused"}) {
            progress(job)
        } else {
            Text("What should your AI know or do?").font(.largeTitle.weight(.semibold))
            TextField("Extract purchase-order part numbers and quantities into valid JSON.",text:$library.objective,axis:.vertical)
                .font(.title3).lineLimit(4...7).textFieldStyle(.plain).padding(18)
                .background(.background,in:RoundedRectangle(cornerRadius:14))
                .overlay(RoundedRectangle(cornerRadius:14).stroke(.quaternary))
                .accessibilityLabel("Describe your AI")
            VStack(spacing:12) {
                HStack {
                    Button("Add files",systemImage:"paperclip") { lib.choose("add") }.keyboardShortcut("o")
                    if !lib.sources.isEmpty {
                        Menu("Choose sources") {
                            ForEach(lib.sources) { src in
                                Toggle(src.name+" · "+src.id.prefix(6),isOn:Binding(get:{lib.selection.contains(src.id)},set:{ on in
                                    if on { lib.selection.insert(src.id) } else { lib.selection.remove(src.id) }
                                }))
                            }
                        }.fixedSize()
                    }
                    Spacer()
                    Text("or drop local files here").foregroundStyle(.secondary)
                }
                if !lib.selection.isEmpty {
                    LazyVGrid(columns:[GridItem(.adaptive(minimum:170))],alignment:.leading) {
                        ForEach(lib.sources.filter {lib.selection.contains($0.id)}) { src in
                            Button { lib.selection.remove(src.id) } label: {
                                Label(src.name,systemImage:"xmark.circle.fill").lineLimit(1)
                            }.accessibilityLabel("Deselect "+src.name)
                        }
                    }
                }
            }.padding(18).overlay(RoundedRectangle(cornerRadius:14).stroke(targeted ? Color.accentColor : .secondary.opacity(0.45),style:StrokeStyle(dash:[5])))
                .dropDestination(for:URL.self) { urls,_ in lib.attach(urls); return true } isTargeted:{ targeted = $0 }
            HStack {
                Picker("Approach",selection:$library.mode) {
                    Text("Automatic").tag("auto")
                    Text("Fine-tune a model").tag("train")
                }.fixedSize()
                Spacer()
                Button("Create AI") {
                    lib.perform(Request(method:"create",text:lib.objective,sources:lib.selection.sorted(),mode:lib.mode))
                }.buttonStyle(.borderedProminent).controlSize(.large).keyboardShortcut(.return,modifiers:.command)
                    .disabled(lib.selection.isEmpty || lib.objective.isEmpty || lib.busy || pressure == "Critical" || ProcessInfo.processInfo.thermalState.rawValue >= 2)
            }
            Text("Automatic uses source search or trains a JSON order extractor. Training requires an approved pack and 48–128 distinct CSV parts. Allow 3 GiB of memory and 5 GiB of free disk. Weights can retain data.")
                .foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
            HStack(spacing:18) {
                if lib.data.installed == false {
                    Button("Set up training in Settings →") { lib.screen = .settings }.buttonStyle(.link)
                }
                if lib.objective.isEmpty && lib.selection.isEmpty {
                    Button("Use sample orders") { lib.sample() }.buttonStyle(.link).disabled(lib.busy)
                }
            }
            if let job = lib.jobs.first, job.state == "Failed" { Text(job.phase).foregroundStyle(.orange) }
        }
    }

    func progress(_ job: Job) -> some View {
        VStack(alignment:.leading,spacing:16) {
            Text(job.state == "Paused" ? "Paused" : job.phase).font(.title.weight(.semibold))
            Text(job.objective).foregroundStyle(.secondary)
            HStack {
                if job.active { Text(Date(timeIntervalSince1970:Double(job.created)),style:.timer).monospacedDigit() }
                Spacer()
                if job.state == "Paused" {
                    Button("Resume") { lib.perform(Request(method:"resume",id:job.id)) }.buttonStyle(.borderedProminent)
                } else if job.state == "Running" {
                    Button("Pause") { lib.perform(Request(method:"pause",id:job.id)) }
                }
                Button("Cancel",role:.destructive) { lib.perform(Request(method:"cancel",id:job.id)) }
            }
            Text("Resuming restarts an interrupted training round from the base model. Completed stages are retained.").foregroundStyle(.secondary)
            details(job)
        }
    }

    func details(_ job:Job) -> some View {
        DisclosureGroup("Technical details") {
            Text(job.events.joined(separator:"\n")).font(.system(.caption,design:.monospaced))
                .frame(maxWidth:.infinity,alignment:.leading).textSelection(.enabled)
        }
    }

    @ViewBuilder var models: some View {
        Text("Models").font(.largeTitle.bold())
        if lib.jobs.isEmpty {
            ContentUnavailableView("No local versions",systemImage:"square.stack.3d.up",description:Text("Create an AI to see its results here."))
        } else {
            Picker("Version",selection:Binding(get:{selected ?? lib.jobs[0].id},set:{selected=$0})) {
                ForEach(lib.jobs) { j in Text("\(j.objective.prefix(42)) · \(j.state) · \(j.id.prefix(6))").tag(j.id) }
            }
            if let job = lib.jobs.first(where:{$0.id == selected}) ?? lib.jobs.first {
                if job.active || job.state == "Paused" { progress(job) }
                else {
                    Text(job.objective).font(.title2.bold())
                    Text("\(job.route)   /   \(job.state)").font(.headline)
                    Text(job.summary.isEmpty ? job.phase : job.summary).textSelection(.enabled)
                    Text(lib.sources.filter{job.sources.contains($0.id)}.map{$0.name+" · "+Date(timeIntervalSince1970:Double($0.created)).formatted()}.joined(separator:"\n")).foregroundStyle(.secondary)
                    if job.usable {
                        Assistant(lib:lib,job:job).id(job.id)
                        HStack {
                            Button("Export…",systemImage:"square.and.arrow.up") { lib.choose("export",id:job.id) }
                            if job.route == "Fine-tuned" {
                                Button("View examples") { lib.perform(Request(method:"examples",id:job.id)) }
                            }
                        }.disabled(lib.busy)
                    }
                    details(job)
                    Button("Delete version…",role:.destructive) { deleteRequest = Request(method:"delete",id:job.id) }.disabled(lib.busy)
                }
            }
        }
    }

    @ViewBuilder var knowledge: some View {
        HStack {
            Text("Knowledge").font(.largeTitle.bold())
            Spacer()
            Button("Add files…") { lib.choose("add") }.disabled(lib.busy)
        }
        Text("Read-only snapshots of local TXT, Markdown, CSV, JSON and JSONL files. Add a changed file to keep a new version.").foregroundStyle(.secondary)
        ForEach(lib.sources) { s in
            VStack(alignment:.leading,spacing:7) {
                HStack {
                    Label(s.name,systemImage:"doc.text").font(.headline)
                    Spacer()
                    Button("Remove…",role:.destructive) { deleteRequest = Request(method:"remove",id:s.id) }.disabled(lib.busy)
                }
                Text("\(s.records) records · \(s.id.prefix(10)) · \(Date(timeIntervalSince1970:Double(s.created)).formatted())").foregroundStyle(.secondary)
                Text(s.preview).lineLimit(3).textSelection(.enabled)
            }
            Divider()
        }
    }

    @ViewBuilder var settings: some View {
        let info = ProcessInfo.processInfo
        Text("Settings").font(.largeTitle.bold())
        GroupBox {
            VStack(alignment:.leading,spacing:12) {
                LabeledContent("Network policy",value:"Strict Offline")
                LabeledContent("Services and tool access",value:"Disabled")
                LabeledContent("Processor",value:MTLCreateSystemDefaultDevice()?.name ?? "Metal unavailable")
                LabeledContent("Memory",value:"\(info.physicalMemory >> 30) GiB · \(pressure)")
                LabeledContent("Free disk",value:"\((lib.data.free ?? 0) >> 30) GiB")
                LabeledContent("Power",value:info.isLowPowerModeEnabled ? "Low power" : "Standard")
                LabeledContent("Thermal state",value:["Nominal","Fair","Serious","Critical"][min(3,info.thermalState.rawValue)])
            }.padding(12)
        }
        Text("Model pack").font(.title2.bold())
        Text("Qwen2.5 0.5B Instruct · Apache 2.0 · 7ae5576")
        Text(lib.data.installed == true ? "Installed. Files are verified before use." : "Import the signed local folder to enable training.")
        Button("Import pack…") { lib.choose("install") }.disabled(lib.busy)
        Divider()
        Text("Privus Formatus\nIntelligence, formed in private.").foregroundStyle(.secondary)
    }
}

struct Assistant: View {
    let lib: Library
    let job: Job
    @State private var preview = false
    @State private var query = ""
    @State private var history: [String] = []
    @State private var waiting = false
    var body: some View {
        VStack(alignment:.leading,spacing:12) {
            if job.route == "Fine-tuned" {
                Text("Single orders only. Qwen2.5 0.5B Instruct · Apache 2.0. Each of two fixture suites requires 15/16 exact answers, all four missing-field cases and no regressions. Older runs without a varied-format score are unverified beyond their source test. Verify every result.").foregroundStyle(.secondary)
            }
            if job.state == "Experimental" {
                Text("Quality checks failed. Review the examples or use more representative order data before creating another version.").foregroundStyle(.orange)
                Toggle("Preview failed candidate",isOn:$preview)
            }
            if job.state != "Experimental" || preview {
                ForEach(history.indices,id:\.self) { i in
                    Text(history[i]).textSelection(.enabled).padding(10).background(.quaternary,in:RoundedRectangle(cornerRadius:9))
                }
                HStack {
                    TextField(job.route == "Retrieval only" ? "Search local sources" : "Ask about one order",text:$query)
                        .textFieldStyle(.roundedBorder).onSubmit(send)
                    if waiting && lib.busy {
                        Button("Stop") { lib.pending?.cancel(); waiting=false }
                    } else { Button("Send",action:send).disabled(query.isEmpty || lib.busy) }
                }
            }
        }
    }
    func send() {
        guard !query.isEmpty, !lib.busy else { return }
        let question = query
        waiting = true
        lib.perform(Request(method:"chat",id:job.id,text:query,preview:preview)) { response in
            history.append(question+"\n\n"+response)
            query = ""
            waiting = false
        }
    }
}
