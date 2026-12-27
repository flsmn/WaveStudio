import argparse
import sys


def main(argv=None):
    parser = argparse.ArgumentParser(description='Wave Studio desktop workbench')
    parser.add_argument('--smoke-test',action='store_true',help='Start, run briefly and close automatically')
    parser.add_argument('--check-integrated-workflow',metavar='OUTPUT_DIR',help='Check all packaged 0.2 experiments, references and offline projects')
    parser.add_argument('--check-integrated-resources',metavar='OUTPUT_DIR',help='Measure combined mask/history/source/two-view use on native MPS')
    parser.add_argument('--check-workflow',metavar='OUTPUT_DIR',help='Run the local integration check and write its artifacts')
    parser.add_argument('--check-mask-workflow',metavar='OUTPUT_DIR',help='Check painting, import, offline mask projects and CPU/MPS fields')
    parser.add_argument('--check-lens-workflow',metavar='OUTPUT_DIR',help='Check all lens templates, shared geometry, editing and offline projects')
    parser.add_argument('--check-source-workflow',metavar='OUTPUT_DIR',help='Check all source/time combinations, run clock, measurements and exports')
    parser.add_argument('--check-performance',metavar='OUTPUT_DIR',help='Measure the Balanced MPS editor/worker with reproducible timings')
    parser.add_argument('--event-loop',choices=('native','pump'),default='native',help='Performance check only: Qt exec or historical processEvents pump')
    parser.add_argument('--performance-seconds',type=int,default=10,help='Performance check only: seconds per case (3–60)')
    parser.add_argument('--without-run-activity',action='store_true',help='Performance check only: disable macOS run activity and worker QoS for A/B comparison')
    parser.add_argument('--accessibility-for-check',action='store_true',help='Performance check only: enable Qt accessibility for comparison')
    parser.add_argument('--performance-case',choices=('all','one_view_economical','two_views_economical','two_views_performance'),default='all')
    parser.add_argument('--performance-warmup',type=int,default=2,help='Performance check only: warmup seconds (2–30)')
    args = parser.parse_args(argv)
    if args.check_integrated_workflow:
        from .integrated_checks import run_integrated_workflow
        return run_integrated_workflow(args.check_integrated_workflow)
    if args.check_integrated_resources:
        from .integrated_resources import run_integrated_resources
        return run_integrated_resources(args.check_integrated_resources)
    if args.check_lens_workflow:
        from .lens_checks import run_lens_workflow
        return run_lens_workflow(args.check_lens_workflow)
    if args.check_source_workflow:
        from .source_checks import run_source_workflow
        return run_source_workflow(args.check_source_workflow)
    if args.check_mask_workflow:
        from .mask_checks import run_mask_workflow
        return run_mask_workflow(args.check_mask_workflow)
    if args.check_performance:
        if not 3<=args.performance_seconds<=60:parser.error('Performance duration must be between 3 and 60 seconds.')
        if not 2<=args.performance_warmup<=30:parser.error('Performance warmup must be between 2 and 30 seconds.')
        from .performance import run_performance
        return run_performance(args.check_performance,args.event_loop,args.performance_seconds,args.without_run_activity,args.accessibility_for_check,args.performance_warmup,args.performance_case)
    if args.check_workflow:
        from .checks import run_workflow
        return run_workflow(args.check_workflow)
    import torch
    torch.set_num_threads(1)  # provisional economical CPU setting; see B03
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QTimer
    from .ui.editor import MainWindow
    app = QApplication.instance() or QApplication(sys.argv[:1])
    from . import __version__
    app.setApplicationName('Wave Studio')
    app.setApplicationVersion(__version__)
    app.setOrganizationName('Wave Studio')
    app.setStyle('Fusion')
    window = MainWindow()
    window.show()
    if args.smoke_test:
        QTimer.singleShot(100,window.run_simulation)
        QTimer.singleShot(900,window.pause_simulation)
        QTimer.singleShot(1100,window.step_simulation)
        QTimer.singleShot(1400,window.reset_simulation)
        QTimer.singleShot(1700,window.close)
    return app.exec()
