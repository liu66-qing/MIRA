import Image from "next/image";
import Link from "next/link";
import { Camera, MousePointerClick } from "lucide-react";
import styles from "./home-prototype.module.css";

export function HomePrototype() {
  return (
    <main className={styles.page}>
      <Image
        src="/images/mira-mirror-home.png"
        alt="朦胧镜面中的人影"
        fill
        priority
        sizes="100vw"
        className={styles.backgroundImage}
      />
      <div className={styles.sceneOverlay} aria-hidden="true" />

      <nav className={styles.nav} aria-label="MIRA primary navigation">
        <Link className={styles.logo} href="/">
          <span className={styles.logoText}>MIRA</span>
        </Link>
        <div className={styles.navLinks}>
          <Link href="/">Home</Link>
          <Link href="/mirror-studio">Mirror Studio</Link>
          <Link href="/my-mirror">My Mirror</Link>
          <Link href="/agent-trace">Agent Trace</Link>
        </div>
        <span className={styles.navMark}>M</span>
      </nav>

      <section className={styles.hero} aria-labelledby="home-title">
        <div className={styles.copyBlock}>
          <div className={styles.brandRow}>
            <h1 className={styles.wordmark}>MIRA</h1>
            <span className={styles.avatarMark}>j</span>
          </div>
          <p id="home-title" className={styles.pixelTitle}>
            看见不止一种自己
          </p>
          <p className={styles.subtitle}>
            别再人群里寻找标准答案。
            <br />
            MIRA 是一面为你而生的风格镜子，
            <br />
            从你的照片出发，
            <br />
            为你找到气质相近的风格参照，
            <br />
            让妆容、穿搭与自我表达，
            <br />
            慢慢变得有迹可循。
          </p>
        </div>

        <Link className={styles.mirrorEntry} href="/mirror-studio" aria-label="轻触镜面进入 Mirror Studio">
          <span className={styles.entryHalo} aria-hidden="true" />
          <span className={styles.entryText}>
            <span>轻触镜面</span>
            <strong>进入 Studio</strong>
          </span>
          <MousePointerClick className={styles.fingerIcon} size={46} strokeWidth={1.7} aria-hidden="true" />
        </Link>
      </section>

      <Link className={styles.uploadButton} href="/mirror-studio" aria-label="上传照片进入 Mirror Studio">
        <Camera size={15} aria-hidden="true" />
        <span>上传照片</span>
      </Link>

      <p className={styles.bottomHint}>迷雾散去，遇到更美的自己</p>
    </main>
  );
}
