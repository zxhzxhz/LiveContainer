//
//  LCAppBannerView.swift
//  LiveContainerSwiftUI
//

import Foundation
import UIKit

final class LCAppBannerRootView: UIView {
    static let bannerHeight: CGFloat = 88

    let runControl = LCAppBannerRunControl()
    let updateControl = LCAppBannerRunControl()

    private let visualBackgroundView = UIView()
    private let iconImageView = UIImageView()
    private let nameLabel = UILabel()
    private let versionLabel = UILabel()
    private let remarkLabel = UILabel()
    private let containerLabel = UILabel()
    private let sharedBadge = LCAppBannerBadgeView(symbolName: "arrowshape.turn.up.left.fill")
    private let jitBadge = LCAppBannerBadgeView(symbolName: "bolt.fill")
    private let lockBadge = LCAppBannerBadgeView(symbolName: "lock.fill")
    private let bit32Badge = LCAppBannerBadgeView(text: "32")
    private let nameSpacer = UIView()
    private let nameStack = UIStackView()
    private let detailStack = UIStackView()
    private var detailTrailingToRunConstraint: NSLayoutConstraint!
    private var detailTrailingToUpdateConstraint: NSLayoutConstraint!
    private var minimumNameWidthConstraint: NSLayoutConstraint!

    private var isControllerFocused = false
    private var currentAccentColor: UIColor = .systemBlue

    override var canBecomeFocused: Bool {
        // The custom focus ring replaces the system focus engine.
        false
    }

    override var intrinsicContentSize: CGSize {
        CGSize(width: UIView.noIntrinsicMetric, height: Self.bannerHeight)
    }

    override init(frame: CGRect) {
        super.init(frame: frame)
        setupView()
    }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
        setupView()
    }

    private func setupView() {
        isOpaque = false
        backgroundColor = .clear
        layer.cornerRadius = 22
        layer.cornerCurve = .continuous
        // Shadows for the controller focus state must be drawn outside the
        // bounds, so the clipping happens on visualBackgroundView instead.
        clipsToBounds = false

        visualBackgroundView.translatesAutoresizingMaskIntoConstraints = false
        visualBackgroundView.isOpaque = false
        visualBackgroundView.isUserInteractionEnabled = false
        visualBackgroundView.layer.cornerRadius = 22
        visualBackgroundView.layer.cornerCurve = .continuous
        visualBackgroundView.clipsToBounds = true

        iconImageView.translatesAutoresizingMaskIntoConstraints = false
        iconImageView.contentMode = .scaleAspectFit
        iconImageView.layer.cornerRadius = 16
        iconImageView.layer.cornerCurve = .continuous
        iconImageView.clipsToBounds = true
        iconImageView.isAccessibilityElement = false

        configureLabel(nameLabel, font: .systemFont(ofSize: 16, weight: .bold))
        // Long display names must stay readable instead of being tail-truncated:
        // allow two lines and shrink the font slightly before cutting anything.
        nameLabel.numberOfLines = 2
        nameLabel.lineBreakMode = .byTruncatingTail
        nameLabel.adjustsFontSizeToFitWidth = true
        nameLabel.minimumScaleFactor = 0.78
        nameLabel.allowsDefaultTighteningForTruncation = true
        configureLabel(versionLabel, font: .systemFont(ofSize: 12))
        configureLabel(remarkLabel, font: .systemFont(ofSize: 10))
        configureLabel(containerLabel, font: .systemFont(ofSize: 8))

        nameLabel.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        nameLabel.setContentHuggingPriority(.defaultHigh, for: .horizontal)
        nameLabel.setContentCompressionResistancePriority(.required, for: .vertical)
        minimumNameWidthConstraint = nameLabel.widthAnchor.constraint(greaterThanOrEqualToConstant: 60)
        minimumNameWidthConstraint.priority = UILayoutPriority(998)
        for badge in [sharedBadge, jitBadge, bit32Badge, lockBadge] {
            // Keep badges readable until the narrowest layouts need room for text.
            badge.setContentCompressionResistancePriority(.required, for: .horizontal)
            badge.setContentHuggingPriority(.required, for: .horizontal)
        }
        nameSpacer.setContentHuggingPriority(.defaultLow, for: .horizontal)
        nameSpacer.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        nameStack.translatesAutoresizingMaskIntoConstraints = false
        nameStack.axis = .horizontal
        nameStack.alignment = .center
        nameStack.spacing = 8
        nameStack.addArrangedSubview(nameLabel)
        nameStack.addArrangedSubview(sharedBadge)
        nameStack.addArrangedSubview(jitBadge)
        nameStack.addArrangedSubview(bit32Badge)
        nameStack.addArrangedSubview(lockBadge)
        nameStack.addArrangedSubview(nameSpacer)

        detailStack.translatesAutoresizingMaskIntoConstraints = false
        detailStack.axis = .vertical
        detailStack.alignment = .fill
        detailStack.distribution = .fill
        detailStack.spacing = 1
        detailStack.addArrangedSubview(nameStack)
        detailStack.addArrangedSubview(versionLabel)
        detailStack.addArrangedSubview(remarkLabel)
        detailStack.addArrangedSubview(containerLabel)
        detailStack.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        detailStack.isAccessibilityElement = true

        runControl.translatesAutoresizingMaskIntoConstraints = false
        updateControl.translatesAutoresizingMaskIntoConstraints = false
        updateControl.setTitle("↑")
        updateControl.isHidden = true
        addSubview(visualBackgroundView)
        addSubview(iconImageView)
        addSubview(detailStack)
        addSubview(updateControl)
        addSubview(runControl)

        detailTrailingToRunConstraint = detailStack.trailingAnchor.constraint(lessThanOrEqualTo: runControl.leadingAnchor, constant: -10)
        detailTrailingToUpdateConstraint = detailStack.trailingAnchor.constraint(lessThanOrEqualTo: updateControl.leadingAnchor, constant: -10)

        let detailTopConstraint = detailStack.topAnchor.constraint(greaterThanOrEqualTo: topAnchor, constant: 10)
        let detailBottomConstraint = detailStack.bottomAnchor.constraint(lessThanOrEqualTo: bottomAnchor, constant: -10)
        // Keep these breakable so a transient frame shorter than the measured
        // height never produces unsatisfiable-constraint logs.
        detailTopConstraint.priority = UILayoutPriority(999)
        detailBottomConstraint.priority = UILayoutPriority(999)

        NSLayoutConstraint.activate([
            visualBackgroundView.leadingAnchor.constraint(equalTo: leadingAnchor),
            visualBackgroundView.trailingAnchor.constraint(equalTo: trailingAnchor),
            visualBackgroundView.topAnchor.constraint(equalTo: topAnchor),
            visualBackgroundView.bottomAnchor.constraint(equalTo: bottomAnchor),

            iconImageView.leadingAnchor.constraint(equalTo: leadingAnchor, constant: 14),
            iconImageView.centerYAnchor.constraint(equalTo: centerYAnchor),
            iconImageView.widthAnchor.constraint(equalToConstant: 60),
            iconImageView.heightAnchor.constraint(equalToConstant: 60),

            detailStack.leadingAnchor.constraint(equalTo: iconImageView.trailingAnchor, constant: 10),
            detailTrailingToRunConstraint,
            detailStack.centerYAnchor.constraint(equalTo: centerYAnchor),
            detailTopConstraint,
            detailBottomConstraint,
            minimumNameWidthConstraint,

            updateControl.trailingAnchor.constraint(equalTo: runControl.leadingAnchor, constant: -8),
            updateControl.centerYAnchor.constraint(equalTo: runControl.centerYAnchor),
            updateControl.widthAnchor.constraint(equalToConstant: 70),
            updateControl.heightAnchor.constraint(equalToConstant: 32),

            runControl.trailingAnchor.constraint(equalTo: trailingAnchor, constant: -14),
            runControl.centerYAnchor.constraint(equalTo: centerYAnchor),
            runControl.widthAnchor.constraint(equalToConstant: 70),
            runControl.heightAnchor.constraint(equalToConstant: 32)
        ])
    }

    /// Horizontal space taken by paddings, the icon and the run button.
    private static let nonTextHorizontalSpace: CGFloat = 178
    private static let updateControlHorizontalSpace: CGFloat = 78

    private func updateNameLayout(forStackWidth width: CGFloat) {
        let stackWidth = max(0, width)
        let badges = [sharedBadge, jitBadge, bit32Badge, lockBadge].filter { !$0.isHidden }
        let badgeWidth = CGFloat(badges.count) * 16
        let minimumNameWidth = min(60, max(0, stackWidth - badgeWidth))
        // Include the final spacing before nameSpacer, then tighten gaps before text.
        let spacingCount = CGFloat(badges.count + 1)
        let spacing = min(8, max(0, (stackWidth - minimumNameWidth - badgeWidth) / spacingCount))
        minimumNameWidthConstraint.constant = minimumNameWidth
        nameStack.spacing = spacing
        setPreferredMaxLayoutWidth(max(1, stackWidth - badgeWidth - spacingCount * spacing))
    }

    /// Height needed to show the given width without clipping the name or the
    /// remark, never smaller than the compact banner height.
    func preferredHeight(forWidth width: CGFloat) -> CGFloat {
        guard width > 0 else {
            return Self.bannerHeight
        }
        let updateSpace = updateControl.isHidden ? 0 : Self.updateControlHorizontalSpace
        let availableStackWidth = max(0, width - Self.nonTextHorizontalSpace - updateSpace)
        updateNameLayout(forStackWidth: availableStackWidth)

        let fittedHeight = systemLayoutSizeFitting(
            CGSize(width: width, height: UIView.layoutFittingCompressedSize.height),
            withHorizontalFittingPriority: .required,
            verticalFittingPriority: .fittingSizeLevel
        ).height
        return max(Self.bannerHeight, ceil(fittedHeight))
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        // Rotation or iPad split view changes the available width after the
        // initial measurement; keep the wrapping width in sync.
        let updateSpace = updateControl.isHidden ? 0 : Self.updateControlHorizontalSpace
        let availableStackWidth = max(0, bounds.width - Self.nonTextHorizontalSpace - updateSpace)
        updateNameLayout(forStackWidth: availableStackWidth)
    }

    /// Updating preferredMaxLayoutWidth invalidates the label's intrinsic size,
    /// so only touch it when the value actually changed to avoid layout loops.
    private func setPreferredMaxLayoutWidth(_ width: CGFloat) {
        if abs(nameLabel.preferredMaxLayoutWidth - width) > 0.5 {
            nameLabel.preferredMaxLayoutWidth = width
        }
    }

    /// Controller focus appearance: a slight spring scale plus a tinted halo.
    func setControllerFocused(_ focused: Bool, animated: Bool = true) {
        guard isControllerFocused != focused else {
            return
        }
        isControllerFocused = focused

        let applyVisuals = {
            if focused {
                self.transform = CGAffineTransform(scaleX: 1.022, y: 1.022)
                self.visualBackgroundView.layer.borderWidth = 2.5
                self.visualBackgroundView.layer.borderColor = self.currentAccentColor.withAlphaComponent(0.95).cgColor
                self.layer.shadowColor = self.currentAccentColor.cgColor
                self.layer.shadowOffset = CGSize(width: 0, height: 4)
                self.layer.shadowRadius = 10
                self.layer.shadowOpacity = 0.45
            } else {
                self.transform = .identity
                self.visualBackgroundView.layer.borderWidth = 0
                self.visualBackgroundView.layer.borderColor = nil
                self.layer.shadowOpacity = 0
            }
        }

        if animated {
            UIView.animate(
                withDuration: 0.22,
                delay: 0,
                usingSpringWithDamping: 0.75,
                initialSpringVelocity: 0.5,
                options: [.beginFromCurrentState, .allowUserInteraction],
                animations: applyVisuals
            )
        } else {
            applyVisuals()
        }
    }

    private func configureLabel(_ label: UILabel, font: UIFont) {
        label.font = font
        label.numberOfLines = 1
        label.lineBreakMode = .byTruncatingTail
        label.isAccessibilityElement = false
    }

    func update(
        model: LCAppModel,
        appInfo: LCAppInfo,
        dynamicColors: Bool,
        darkModeIcon: Bool,
        traitCollection: UITraitCollection
    ) {
        let icon = appInfo.iconIsDarkIcon(darkModeIcon) ?? UIImage()
        let mainColor = Self.extractMainHueColor(appInfo: appInfo, icon: icon, darkModeIcon: darkModeIcon)
        let accentColor = dynamicColors ? mainColor : (UIColor(named: "FontColor") ?? .systemBlue)
        currentAccentColor = accentColor
        let textColor = Self.readableTextColor(for: accentColor, traitCollection: traitCollection)

        iconImageView.image = icon
        nameLabel.text = model.displayName
        nameLabel.textColor = .label
        versionLabel.text = "\(model.version) - \(model.bundleIdentifier)"
        versionLabel.textColor = textColor
        remarkLabel.text = model.uiRemark
        remarkLabel.textColor = textColor.withAlphaComponent(0.8)
        remarkLabel.isHidden = model.uiRemark.isEmpty
        containerLabel.text = model.uiSelectedContainer?.name ?? "lc.appBanner.noDataFolder".loc
        containerLabel.textColor = textColor

        sharedBadge.isHidden = !model.uiIsShared
        sharedBadge.backgroundColor = UIColor(named: "BadgeColor") ?? .systemOrange
        jitBadge.isHidden = !model.uiIsJITNeeded || model.uiIs32bit
        jitBadge.backgroundColor = UIColor(named: "JITBadgeColor") ?? .systemPurple
        lockBadge.isHidden = !model.uiIsLocked || model.uiIsHidden
        lockBadge.backgroundColor = UIColor(named: "BadgeColor") ?? .systemOrange
        bit32Badge.isHidden = !model.uiIs32bit
        bit32Badge.backgroundColor = UIColor(named: "32BitBadgeColor") ?? .systemBlue

        visualBackgroundView.backgroundColor = dynamicColors
            ? mainColor.withAlphaComponent(0.5)
            : (UIColor(named: "AppBannerBG") ?? .secondarySystemBackground)
        runControl.update(
            color: accentColor,
            isSigning: model.isSigningInProgress,
            progress: model.signProgress,
            isEnabled: !model.isAppRunning
        )

        let showsUpdate = model.sourceUpdate != nil
        if updateControl.isHidden == showsUpdate {
            detailTrailingToRunConstraint.isActive = !showsUpdate
            detailTrailingToUpdateConstraint.isActive = showsUpdate
            updateControl.isHidden = !showsUpdate
            invalidateIntrinsicContentSize()
            setNeedsLayout()
        }
        updateControl.update(
            color: .systemGreen,
            isSigning: false,
            progress: 0,
            isEnabled: !model.isAppRunning && !model.isSigningInProgress && DataManager.shared.model.multiLCStatus != 2
        )
        updateControl.accessibilityLabel = "lc.sources.update.accessibility %@".localizeWithFormat(model.displayName)

        var accessibilityParts = [model.displayName, "\(model.version) - \(model.bundleIdentifier)"]
        if !model.uiRemark.isEmpty {
            accessibilityParts.append(model.uiRemark)
        }
        accessibilityParts.append(model.uiSelectedContainer?.name ?? "lc.appBanner.noDataFolder".loc)
        detailStack.accessibilityLabel = accessibilityParts.joined(separator: ", ")
    }

    private static func extractMainHueColor(appInfo: LCAppInfo, icon: UIImage, darkModeIcon: Bool) -> UIColor {
        if darkModeIcon, let cachedColor = appInfo.cachedColorDark {
            return cachedColor
        }
        if !darkModeIcon, let cachedColor = appInfo.cachedColor {
            return cachedColor
        }

        guard let cgImage = icon.cgImage else {
            return .clear
        }

        var pixelData = [UInt8](repeating: 0, count: 4)
        guard let context = CGContext(
            data: &pixelData,
            width: 1,
            height: 1,
            bitsPerComponent: 8,
            bytesPerRow: 4,
            space: CGColorSpaceCreateDeviceRGB(),
            bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
        ) else {
            return .clear
        }
        context.draw(cgImage, in: CGRect(x: 0, y: 0, width: 1, height: 1))

        let averageColor = UIColor(
            red: CGFloat(pixelData[0]) / 255,
            green: CGFloat(pixelData[1]) / 255,
            blue: CGFloat(pixelData[2]) / 255,
            alpha: 1
        )
        var hue: CGFloat = 0
        var saturation: CGFloat = 0
        var brightness: CGFloat = 0
        var alpha: CGFloat = 0
        averageColor.getHue(&hue, saturation: &saturation, brightness: &brightness, alpha: &alpha)

        let color: UIColor
        if brightness < 0.1 && saturation < 0.1 {
            color = .systemRed
        } else {
            color = UIColor(hue: hue, saturation: saturation, brightness: max(brightness, 0.3), alpha: 1)
        }

        if darkModeIcon {
            appInfo.cachedColorDark = color
        } else {
            appInfo.cachedColor = color
        }
        return color
    }

    private static func readableTextColor(for color: UIColor, traitCollection: UITraitCollection) -> UIColor {
        let resolvedColor = color.resolvedColor(with: traitCollection)
        let systemBackground = UIColor.systemBackground.resolvedColor(with: traitCollection)
        var red: CGFloat = 0
        var green: CGFloat = 0
        var blue: CGFloat = 0
        var alpha: CGFloat = 0
        var backgroundRed: CGFloat = 0
        var backgroundGreen: CGFloat = 0
        var backgroundBlue: CGFloat = 0
        var backgroundAlpha: CGFloat = 0
        resolvedColor.getRed(&red, green: &green, blue: &blue, alpha: &alpha)
        systemBackground.getRed(
            &backgroundRed,
            green: &backgroundGreen,
            blue: &backgroundBlue,
            alpha: &backgroundAlpha
        )

        red = 0.5 * red + 0.5 * backgroundRed
        green = 0.5 * green + 0.5 * backgroundGreen
        blue = 0.5 * blue + 0.5 * backgroundBlue
        let brightness = 0.2126 * red + 0.7152 * green + 0.0722 * blue
        let offset: CGFloat = brightness < 0.5 ? 0.4 : -0.4
        return UIColor(
            red: min(max(red + offset, 0), 1),
            green: min(max(green + offset, 0), 1),
            blue: min(max(blue + offset, 0), 1),
            alpha: 1
        )
    }
}

private final class LCAppBannerBadgeView: UIView {
    private let contentView: UIView

    convenience init(symbolName: String) {
        let imageView = UIImageView(image: UIImage(
            systemName: symbolName,
            withConfiguration: UIImage.SymbolConfiguration(pointSize: 8)
        ))
        imageView.tintColor = .white
        imageView.contentMode = .center
        self.init(contentView: imageView)
    }

    convenience init(text: String) {
        let label = UILabel()
        label.text = text
        label.textColor = .white
        label.font = .systemFont(ofSize: 8)
        label.textAlignment = .center
        self.init(contentView: label)
    }

    private init(contentView: UIView) {
        self.contentView = contentView
        super.init(frame: .zero)
        setupView()
    }

    required init?(coder: NSCoder) {
        return nil
    }

    private func setupView() {
        translatesAutoresizingMaskIntoConstraints = false
        layer.cornerRadius = 8
        clipsToBounds = true
        isAccessibilityElement = false

        contentView.translatesAutoresizingMaskIntoConstraints = false
        addSubview(contentView)
        let preferredWidthConstraint = widthAnchor.constraint(equalToConstant: 16)
        // Only sacrifice badge width when even zero spacing exhausts the text area.
        preferredWidthConstraint.priority = UILayoutPriority(999)
        NSLayoutConstraint.activate([
            preferredWidthConstraint,
            heightAnchor.constraint(equalToConstant: 16),
            contentView.leadingAnchor.constraint(equalTo: leadingAnchor),
            contentView.trailingAnchor.constraint(equalTo: trailingAnchor),
            contentView.topAnchor.constraint(equalTo: topAnchor),
            contentView.bottomAnchor.constraint(equalTo: bottomAnchor)
        ])
    }
}

final class LCAppBannerRunControl: UIControl {
    override var canBecomeFocused: Bool {
        false
    }

    private let baseLayer = CALayer()
    private let progressCircleLayer = CALayer()
    private let titleLabel = UILabel()
    private let activityIndicator = UIActivityIndicatorView(style: .medium)
    private var progress = 0.0

    override var intrinsicContentSize: CGSize {
        CGSize(width: 70, height: 32)
    }

    override init(frame: CGRect) {
        super.init(frame: frame)
        setupView()
    }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
        setupView()
    }

    private func setupView() {
        clipsToBounds = true
        layer.addSublayer(baseLayer)
        layer.addSublayer(progressCircleLayer)

        titleLabel.translatesAutoresizingMaskIntoConstraints = false
        titleLabel.text = "lc.appBanner.run".loc
        titleLabel.textColor = .white
        titleLabel.font = .systemFont(ofSize: 16, weight: .bold)
        titleLabel.textAlignment = .center
        titleLabel.adjustsFontSizeToFitWidth = true
        titleLabel.minimumScaleFactor = 0.1
        titleLabel.isUserInteractionEnabled = false

        activityIndicator.translatesAutoresizingMaskIntoConstraints = false
        activityIndicator.color = .white
        activityIndicator.hidesWhenStopped = true
        activityIndicator.isUserInteractionEnabled = false

        addSubview(titleLabel)
        addSubview(activityIndicator)
        NSLayoutConstraint.activate([
            titleLabel.leadingAnchor.constraint(equalTo: leadingAnchor, constant: 8),
            titleLabel.trailingAnchor.constraint(equalTo: trailingAnchor, constant: -8),
            titleLabel.topAnchor.constraint(equalTo: topAnchor),
            titleLabel.bottomAnchor.constraint(equalTo: bottomAnchor),
            activityIndicator.centerXAnchor.constraint(equalTo: centerXAnchor),
            activityIndicator.centerYAnchor.constraint(equalTo: centerYAnchor)
        ])

        isAccessibilityElement = true
        accessibilityTraits = .button
        accessibilityLabel = "lc.appBanner.run".loc
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        layer.cornerRadius = bounds.height / 2
        baseLayer.frame = bounds

        let width = bounds.width
        progressCircleLayer.frame = CGRect(
            x: (CGFloat(progress) - 2) * width,
            y: bounds.height / 2 - width,
            width: width * 2,
            height: width * 2
        )
        progressCircleLayer.cornerRadius = width
    }

    override func point(inside point: CGPoint, with event: UIEvent?) -> Bool {
        bounds.insetBy(dx: -4, dy: -6).contains(point)
    }

    func setTitle(_ title: String) {
        titleLabel.text = title
        accessibilityLabel = title
    }

    func update(color: UIColor, isSigning: Bool, progress: Double, isEnabled: Bool) {
        self.progress = min(max(progress, 0), 1)
        self.isEnabled = isEnabled

        baseLayer.backgroundColor = color.withAlphaComponent(isSigning ? 0.2 : 1).cgColor
        progressCircleLayer.backgroundColor = color.cgColor
        progressCircleLayer.isHidden = !isSigning
        titleLabel.isHidden = isSigning
        if isSigning {
            activityIndicator.startAnimating()
            accessibilityValue = NumberFormatter.localizedString(from: NSNumber(value: self.progress), number: .percent)
        } else {
            activityIndicator.stopAnimating()
            accessibilityValue = nil
        }
        accessibilityTraits = isEnabled ? .button : [.button, .notEnabled]
        setNeedsLayout()
    }
}

