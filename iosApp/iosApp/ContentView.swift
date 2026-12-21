import UIKit
import SwiftUI
import Shared

struct ComposeView: UIViewControllerRepresentable {
    let navigator: Navigator

    func makeUIViewController(context: Self.Context) -> UIViewController {
        MainViewControllerKt.mainViewController(navigator: navigator)
    }

    func updateUIViewController(_ uiViewController: UIViewController, context: Self.Context) {}
}

struct ContentView: View {
    @State private var navigator = Navigator()

    var body: some View {
        ComposeView(navigator: navigator)
            .ignoresSafeArea()
            .onOpenURL { navigator.openLink(url: $0.absoluteString) }
    }
}
